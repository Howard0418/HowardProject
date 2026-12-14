"""Standard API envelope, Decimal string serialization, and Auth/CSRF helpers."""

from __future__ import annotations

import secrets
from datetime import datetime, timezone
from decimal import Decimal
from typing import Any

from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError
from fastapi import Request

from ims.config import Settings

SESSION_COOKIE_NAME = "ims_session_id"
_PH = PasswordHasher()


class ImsAppError(Exception):
    """Structured domain/application error translated to standard API response."""

    def __init__(self, code: str, message: str, status_code: int = 400, details: list[object] | None = None) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.status_code = status_code
        self.details = details or []


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def dec_str(value: Decimal | str | None) -> str | None:
    """Serialize exact Decimal to Canonical Decimal String (never float/scientific)."""
    if value is None:
        return None
    d = value if isinstance(value, Decimal) else Decimal(str(value))
    if d.is_nan() or d.is_infinite():
        raise ValueError("Decimal cannot be NaN or Infinite")
    return format(d, "f")


def metric(
    value: Decimal | str | None,
    status: str = "ACTUAL",
    reason: str | None = None,
) -> dict[str, Any]:
    """Tri-state financial metric object per docs/api-spec.md §1.2."""
    out: dict[str, Any] = {
        "value": dec_str(value) if status not in {"UNKNOWN", "UNDEFINED_DIV_ZERO"} else None,
        "status": status,
    }
    if reason:
        out["reason"] = reason
    return out


def ok_response(request: Request, data: Any) -> dict[str, Any]:
    """Standard IMS success envelope."""
    cfg: Settings = request.app.state.settings
    request_id = getattr(request.state, "request_id", "")
    return {
        "meta": {
            "environment": cfg.env,
            "request_id": request_id,
            "timestamp_utc": utc_now_iso(),
            "formula_version": cfg.formula_version,
        },
        "data": data,
    }


def hash_password(password: str) -> str:
    return _PH.hash(password)


def verify_password(password_hash: str, password: str) -> bool:
    try:
        return _PH.verify(password_hash, password)
    except VerifyMismatchError:
        return False


def generate_token(nbytes: int = 32) -> str:
    return secrets.token_urlsafe(nbytes)


def require_session(request: Request) -> dict[str, Any]:
    """Validate HttpOnly session cookie against runtime auth store."""
    state = request.app.state.runtime
    session_id = request.cookies.get(SESSION_COOKIE_NAME)
    if not session_id or session_id not in state.sessions:
        raise ImsAppError(
            code="AUTH_REQUIRED",
            message="請先登入後再存取此資源",
            status_code=401,
        )
    return state.sessions[session_id]


def require_csrf(request: Request) -> dict[str, Any]:
    """Validate both session cookie and X-CSRF-Token header for state-changing requests."""
    session = require_session(request)
    csrf_header = request.headers.get("X-CSRF-Token", "")
    if not csrf_header or not secrets.compare_digest(csrf_header, session["csrf_token"]):
        raise ImsAppError(
            code="FORBIDDEN_OP",
            message="CSRF 驗證失敗，請重新整理頁面後再試",
            status_code=403,
        )
    return session
