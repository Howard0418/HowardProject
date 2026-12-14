"""MOD-04 Local Authentication, Argon2id, Lockout, SHA-256 Sessions & CSRF Service."""

from __future__ import annotations

import hashlib
import hmac
import json
import secrets
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from uuid import uuid4

from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError
from sqlalchemy import select
from sqlalchemy.orm import Session

from ims.infrastructure.logging.masker import SensitiveDataMasker
from ims.infrastructure.persistence.models.system import AuditLogModel, UserModel, UserSessionModel

COMMON_WEAK_PASSWORDS: frozenset[str] = frozenset(
    {
        "123456789012",
        "password1234",
        "qwerty123456",
        "admin1234567",
        "ims123456789",
        "000000000000",
    }
)


class AuthError(Exception):
    def __init__(self, code: str, message: str, status_code: int = 401) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.status_code = status_code


@dataclass(frozen=True)
class IssuedSession:
    session_id: str
    user_id: str
    username: str
    raw_token: str
    csrf_token: str
    expires_at_utc: str


def _utc_now(now: datetime | None = None) -> datetime:
    return now if now is not None else datetime.now(timezone.utc)


def _iso(dt: datetime) -> str:
    return dt.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")


def _parse_iso(ts: str) -> datetime:
    return datetime.fromisoformat(ts.replace("Z", "+00:00"))


def hash_session_token(raw_token: str) -> str:
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


def derive_csrf_token(raw_token: str, salt: str = "ims-csrf-v1") -> str:
    return hmac.new(salt.encode("utf-8"), raw_token.encode("utf-8"), hashlib.sha256).hexdigest()


def validate_ws_origin(origin: str | None, allowed_origins: set[str] | None = None) -> bool:
    """Validate WebSocket Origin against strict localhost allowlist."""
    if not origin:
        return False
    allowed = allowed_origins or {
        "http://127.0.0.1:5173",
        "http://localhost:5173",
        "http://127.0.0.1:8000",
        "http://localhost:8000",
        "http://127.0.0.1:8010",
        "http://localhost:8010",
    }
    return origin in allowed


class AuthService:
    """SQLite-backed MOD-04 Auth service complying strictly with docs/security.md §2."""

    def __init__(
        self,
        session: Session,
        environment: str = "mock",
        idle_timeout_minutes: int = 30,
        absolute_ttl_hours: int = 24,
        max_failed_attempts: int = 5,
    ) -> None:
        self._db = session
        self._env = environment
        self._idle_timeout = timedelta(minutes=idle_timeout_minutes)
        self._absolute_ttl = timedelta(hours=absolute_ttl_hours)
        self._max_failed_attempts = max_failed_attempts
        self._ph = PasswordHasher()

    def _audit(
        self,
        action: str,
        result: str,
        user_id: str | None = None,
        details: dict[str, object] | None = None,
        now: datetime | None = None,
    ) -> None:
        masked = SensitiveDataMasker.mask_value(details or {})
        self._db.add(
            AuditLogModel(
                environment=self._env,
                actor_type="USER" if user_id else "ANONYMOUS",
                actor_user_id=user_id,
                category="AUTH",
                action=action,
                resource_type="USER",
                resource_id=user_id,
                result=result,
                details_masked_json=json.dumps(masked, ensure_ascii=False),
                occurred_at_utc=_iso(_utc_now(now)),
            )
        )

    @staticmethod
    def validate_password_strength(password: str) -> None:
        if len(password) < 12:
            raise AuthError("VALIDATION_ERROR", "密碼長度至少須 12 個字元", status_code=422)
        if password.lower() in COMMON_WEAK_PASSWORDS:
            raise AuthError("VALIDATION_ERROR", "禁止使用常見弱密碼，請更換較高強度密碼", status_code=422)

    def setup_owner(self, username: str, password: str, now: datetime | None = None) -> IssuedSession:
        existing = self._db.execute(select(UserModel).limit(1)).scalar_one_or_none()
        if existing is not None:
            raise AuthError("FORBIDDEN_OP", "本機擁有者帳號已存在，禁止重複初始化", status_code=403)
        self.validate_password_strength(password)
        ts = _iso(_utc_now(now))
        user = UserModel(
            id=f"usr-{uuid4().hex[:12]}",
            username=username.strip(),
            password_hash=self._ph.hash(password),
            is_active=1,
            failed_login_attempts=0,
            locked_until_utc=None,
            last_login_at_utc=ts,
            created_at_utc=ts,
            updated_at_utc=ts,
        )
        self._db.add(user)
        self._db.flush()
        issued = self._create_session(user, now=now)
        self._audit("AUTH_SETUP", "SUCCESS", user.id, {"username": user.username}, now=now)
        self._db.flush()
        return issued

    def login(self, username: str, password: str, now: datetime | None = None) -> IssuedSession:
        current = _utc_now(now)
        user = self._db.execute(select(UserModel).where(UserModel.username == username.strip())).scalar_one_or_none()
        if user is None or user.is_active != 1:
            self._audit("AUTH_LOGIN", "FAILURE", None, {"username": username, "reason": "invalid"}, now=current)
            self._db.flush()
            raise AuthError("AUTH_REQUIRED", "帳號或密碼錯誤", status_code=401)

        if user.locked_until_utc is not None and _parse_iso(user.locked_until_utc) > current:
            self._audit("AUTH_LOGIN_LOCKED", "BLOCKED", user.id, {"locked_until_utc": user.locked_until_utc}, now=current)
            self._db.flush()
            raise AuthError("AUTH_LOCKED", "登入失敗次數過多，帳號暫時鎖定", status_code=429)

        try:
            self._ph.verify(user.password_hash, password)
        except VerifyMismatchError:
            user.failed_login_attempts += 1
            if user.failed_login_attempts >= self._max_failed_attempts:
                # Exponential backoff: 15m -> 30m -> 60m
                lock_tier = min(2, (user.failed_login_attempts - self._max_failed_attempts) // self._max_failed_attempts)
                lock_minutes = 15 * (2**lock_tier)
                user.locked_until_utc = _iso(current + timedelta(minutes=lock_minutes))
            user.updated_at_utc = _iso(current)
            self._audit(
                "AUTH_LOGIN",
                "FAILURE",
                user.id,
                {"failed_attempts": user.failed_login_attempts, "locked_until_utc": user.locked_until_utc},
                now=current,
            )
            self._db.flush()
            raise AuthError("AUTH_REQUIRED", "帳號或密碼錯誤", status_code=401)

        user.failed_login_attempts = 0
        user.locked_until_utc = None
        user.last_login_at_utc = _iso(current)
        user.updated_at_utc = _iso(current)
        issued = self._create_session(user, now=current)
        self._audit("AUTH_LOGIN", "SUCCESS", user.id, {"session_id": issued.session_id}, now=current)
        self._db.flush()
        return issued

    def verify_session(self, raw_token: str, now: datetime | None = None) -> UserSessionModel:
        current = _utc_now(now)
        token_hash = hash_session_token(raw_token)
        rec = self._db.execute(
            select(UserSessionModel).where(UserSessionModel.session_token_hash == token_hash)
        ).scalar_one_or_none()
        if rec is None or rec.revoked_at_utc is not None:
            raise AuthError("AUTH_REQUIRED", "Session 無效或已登出", status_code=401)
        if _parse_iso(rec.expires_at_utc) <= current:
            rec.revoked_at_utc = _iso(current)
            self._db.flush()
            raise AuthError("AUTH_REQUIRED", "Session 已逾時，請重新登入", status_code=401)
        if _parse_iso(rec.last_seen_at_utc) + self._idle_timeout <= current:
            rec.revoked_at_utc = _iso(current)
            self._db.flush()
            raise AuthError("AUTH_REQUIRED", "閒置逾時，請重新登入", status_code=401)
        rec.last_seen_at_utc = _iso(current)
        self._db.flush()
        return rec

    @staticmethod
    def verify_csrf(raw_token: str, csrf_header: str) -> bool:
        expected = derive_csrf_token(raw_token)
        return bool(csrf_header) and hmac.compare_digest(expected, csrf_header)

    def logout(self, raw_token: str, now: datetime | None = None) -> None:
        current = _utc_now(now)
        rec = self._db.execute(
            select(UserSessionModel).where(UserSessionModel.session_token_hash == hash_session_token(raw_token))
        ).scalar_one_or_none()
        if rec and rec.revoked_at_utc is None:
            rec.revoked_at_utc = _iso(current)
            self._audit("AUTH_LOGOUT", "SUCCESS", rec.user_id, {"session_id": rec.id}, now=current)
            self._db.flush()

    def change_password(
        self,
        raw_token: str,
        current_password: str,
        new_password: str,
        now: datetime | None = None,
    ) -> IssuedSession:
        current = _utc_now(now)
        sess = self.verify_session(raw_token, now=current)
        user = self._db.execute(select(UserModel).where(UserModel.id == sess.user_id)).scalar_one()
        try:
            self._ph.verify(user.password_hash, current_password)
        except VerifyMismatchError:
            self._audit("AUTH_PASSWORD_CHANGE", "FAILURE", user.id, {"reason": "bad_current_password"}, now=current)
            self._db.flush()
            raise AuthError("AUTH_REQUIRED", "目前密碼錯誤", status_code=401)

        self.validate_password_strength(new_password)
        user.password_hash = self._ph.hash(new_password)
        user.updated_at_utc = _iso(current)

        # Revoke ALL existing active sessions for this user (forced session rotation)
        active_sessions = self._db.execute(
            select(UserSessionModel).where(
                UserSessionModel.user_id == user.id,
                UserSessionModel.revoked_at_utc.is_(None),
            )
        ).scalars()
        for s in active_sessions:
            s.revoked_at_utc = _iso(current)

        new_issued = self._create_session(user, now=current)
        self._audit("AUTH_PASSWORD_CHANGE", "SUCCESS", user.id, {"rotated_session_id": new_issued.session_id}, now=current)
        self._db.flush()
        return new_issued

    def _create_session(self, user: UserModel, now: datetime | None = None) -> IssuedSession:
        current = _utc_now(now)
        raw_token = secrets.token_urlsafe(32)
        expires = current + self._absolute_ttl
        rec = UserSessionModel(
            id=f"ses-{uuid4().hex[:12]}",
            user_id=user.id,
            session_token_hash=hash_session_token(raw_token),
            client_label="web",
            ip_address="127.0.0.1",
            last_seen_at_utc=_iso(current),
            expires_at_utc=_iso(expires),
            revoked_at_utc=None,
            created_at_utc=_iso(current),
        )
        self._db.add(rec)
        return IssuedSession(
            session_id=rec.id,
            user_id=user.id,
            username=user.username,
            raw_token=raw_token,
            csrf_token=derive_csrf_token(raw_token),
            expires_at_utc=_iso(expires),
        )
