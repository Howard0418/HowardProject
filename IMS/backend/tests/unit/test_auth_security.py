"""Unit & persistence security tests for MOD-04 Auth, Session Rotation & SecretStore (TASK-040)."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest
from sqlalchemy import select

from ims.application.auth import AuthError, AuthService, hash_session_token, validate_ws_origin
from ims.infrastructure.persistence.database import Base, build_sqlite_engine, create_session_factory
from ims.infrastructure.persistence.models.system import AuditLogModel, UserModel, UserSessionModel
from ims.infrastructure.security import InMemorySecretStore, build_secret_ref_key


def _make_session(tmp_path: Path):
    engine = build_sqlite_engine(tmp_path / "auth_test.db")
    Base.metadata.create_all(engine)
    return create_session_factory(engine)()


def test_setup_password_strength_and_sha256_session_storage(tmp_path: Path) -> None:
    db = _make_session(tmp_path)
    svc = AuthService(db, environment="mock")

    # Reject short & common weak passwords
    with pytest.raises(AuthError) as exc1:
        svc.setup_owner("owner", "short123")
    assert exc1.value.status_code == 422

    with pytest.raises(AuthError) as exc2:
        svc.setup_owner("owner", "password1234")
    assert exc2.value.status_code == 422

    # Valid >= 12 char password succeeds
    issued = svc.setup_owner("owner", "StrongImsPass!2026")
    db.commit()

    # Duplicate setup rejected (403)
    with pytest.raises(AuthError) as dup:
        svc.setup_owner("other", "AnotherStrongPass!2026")
    assert dup.value.status_code == 403

    # Verify Argon2id hash (never plaintext) & SHA-256 session token hash (never raw token)
    user = db.execute(select(UserModel)).scalar_one()
    assert user.password_hash.startswith("$argon2")
    assert "StrongImsPass!2026" not in user.password_hash

    sess = db.execute(select(UserSessionModel)).scalar_one()
    assert sess.session_token_hash == hash_session_token(issued.raw_token)
    assert sess.session_token_hash != issued.raw_token
    assert svc.verify_csrf(issued.raw_token, issued.csrf_token) is True
    assert svc.verify_csrf(issued.raw_token, "wrong-csrf") is False
    assert validate_ws_origin("http://127.0.0.1:8010") is True
    assert validate_ws_origin("https://evil.example.com") is False


def test_five_failed_logins_trigger_lockout_and_audit_log(tmp_path: Path) -> None:
    db = _make_session(tmp_path)
    svc = AuthService(db, environment="mock")
    t0 = datetime(2026, 12, 3, 8, 0, 0, tzinfo=timezone.utc)
    svc.setup_owner("owner", "StrongImsPass!2026", now=t0)
    db.commit()

    for i in range(5):
        with pytest.raises(AuthError) as err:
            svc.login("owner", "WrongPassword123!", now=t0 + timedelta(seconds=i + 1))
        assert err.value.code == "AUTH_REQUIRED"
        assert err.value.message == "帳號或密碼錯誤"

    # 6th attempt even with CORRECT password is locked (429)
    with pytest.raises(AuthError) as locked:
        svc.login("owner", "StrongImsPass!2026", now=t0 + timedelta(minutes=1))
    assert locked.value.code == "AUTH_LOCKED"
    assert locked.value.status_code == 429

    # After 15m lockout expires, login succeeds again
    resumed = svc.login("owner", "StrongImsPass!2026", now=t0 + timedelta(minutes=16))
    assert resumed.username == "owner"

    audits = db.execute(select(AuditLogModel)).scalars().all()
    assert any(a.action == "AUTH_LOGIN_LOCKED" and a.result == "BLOCKED" for a in audits)


def test_idle_timeout_logout_and_password_change_rotates_sessions(tmp_path: Path) -> None:
    db = _make_session(tmp_path)
    svc = AuthService(db, environment="mock", idle_timeout_minutes=30)
    t0 = datetime(2026, 12, 3, 8, 0, 0, tzinfo=timezone.utc)
    s1 = svc.setup_owner("owner", "StrongImsPass!2026", now=t0)

    # Valid before idle timeout
    svc.verify_session(s1.raw_token, now=t0 + timedelta(minutes=10))

    # Password change revokes old session and issues new rotated token
    s2 = svc.change_password(
        s1.raw_token,
        "StrongImsPass!2026",
        "NewerStrongerPass#2026",
        now=t0 + timedelta(minutes=12),
    )
    assert s2.raw_token != s1.raw_token
    with pytest.raises(AuthError):
        svc.verify_session(s1.raw_token, now=t0 + timedelta(minutes=13))

    # Idle timeout expires s2 after 31m inactivity
    with pytest.raises(AuthError):
        svc.verify_session(s2.raw_token, now=t0 + timedelta(minutes=45))


def test_secret_store_key_naming_and_in_memory_isolation() -> None:
    store = InMemorySecretStore()
    ref = build_secret_ref_key("prod", "notify", "line_channel_token")
    assert ref == "ims:prod:notify:line_channel_token"

    store.set_secret(ref, "SECRET_TOKEN_XYZ")
    assert store.has_secret(ref) is True
    assert store.get_secret(ref) == "SECRET_TOKEN_XYZ"
    store.delete_secret(ref)
    assert store.has_secret(ref) is False

    with pytest.raises(ValueError):
        build_secret_ref_key("invalid_env", "notify", "bad key")
