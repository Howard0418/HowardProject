"""Auth & Session REST endpoints per docs/api-spec.md §2.1."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, Request, Response
from pydantic import BaseModel, Field

from ims.presentation.api.envelope import (
    ImsAppError,
    SESSION_COOKIE_NAME,
    generate_token,
    hash_password,
    ok_response,
    require_csrf,
    utc_now_iso,
    verify_password,
)
from ims.presentation.api.state import UserRecord

router = APIRouter(prefix="/api/v1/auth", tags=["auth"])


class AuthCredentials(BaseModel):
    username: str = Field(min_length=3, max_length=64)
    password: str = Field(min_length=8, max_length=128)


class PasswordChangePayload(BaseModel):
    current_password: str = Field(min_length=1, max_length=128)
    new_password: str = Field(min_length=8, max_length=128)


def _issue_session(request: Request, response: Response, username: str) -> dict[str, str]:
    state = request.app.state.runtime
    session_id = generate_token(32)
    csrf_token = generate_token(24)
    state.sessions[session_id] = {
        "session_id": session_id,
        "username": username,
        "csrf_token": csrf_token,
        "created_at_utc": utc_now_iso(),
    }
    response.set_cookie(
        key=SESSION_COOKIE_NAME,
        value=session_id,
        httponly=True,
        samesite="lax",
        secure=False,
        path="/",
    )
    return {"username": username, "csrf_token": csrf_token}


@router.get("/status")
def auth_status(request: Request) -> dict[str, object]:
    state = request.app.state.runtime
    session_id = request.cookies.get(SESSION_COOKIE_NAME)
    session = state.sessions.get(session_id) if session_id else None
    return ok_response(
        request,
        {
            "initialized": len(state.users) > 0,
            "authenticated": session is not None,
            "username": session["username"] if session else None,
            "csrf_token": session["csrf_token"] if session else None,
            "environment": state.env,
        },
    )


@router.post("/setup", status_code=201)
def auth_setup(payload: AuthCredentials, request: Request, response: Response) -> dict[str, object]:
    state = request.app.state.runtime
    if state.users:
        raise ImsAppError(
            code="FORBIDDEN_OP",
            message="本機擁有者帳號已初始化，禁止重複建立",
            status_code=403,
        )
    state.users[payload.username] = UserRecord(
        username=payload.username,
        password_hash=hash_password(payload.password),
    )
    session_info = _issue_session(request, response, payload.username)
    state.append_audit("AUTH_SETUP", payload.username, "owner_account", "首次建立本機擁有者帳號")
    return ok_response(request, {"initialized": True, "authenticated": True, **session_info})


@router.post("/login")
def auth_login(payload: AuthCredentials, request: Request, response: Response) -> dict[str, object]:
    state = request.app.state.runtime
    user = state.users.get(payload.username)
    now = datetime.now(timezone.utc)
    if user and user.locked_until and user.locked_until > now:
        raise ImsAppError(
            code="AUTH_LOCKED",
            message="密碼錯誤次數過多，帳號暫時鎖定 15 分鐘",
            status_code=429,
        )
    if not user or not verify_password(user.password_hash, payload.password):
        if user:
            user.failed_attempts += 1
            if user.failed_attempts >= 5:
                user.locked_until = now + timedelta(minutes=15)
        state.append_audit("AUTH_LOGIN_FAILED", payload.username, "session", "登入驗證失敗")
        raise ImsAppError(
            code="AUTH_REQUIRED",
            message="帳號或密碼錯誤",
            status_code=401,
        )
    user.failed_attempts = 0
    user.locked_until = None
    session_info = _issue_session(request, response, user.username)
    state.append_audit("AUTH_LOGIN", user.username, "session", "登入成功")
    return ok_response(request, {"authenticated": True, **session_info})


@router.post("/logout")
def auth_logout(
    request: Request,
    response: Response,
    session: dict[str, str] = Depends(require_csrf),
) -> dict[str, object]:
    state = request.app.state.runtime
    state.sessions.pop(session["session_id"], None)
    response.delete_cookie(SESSION_COOKIE_NAME, path="/")
    state.append_audit("AUTH_LOGOUT", session["username"], "session", "登出並撤銷 Session")
    return ok_response(request, {"authenticated": False})


@router.post("/password")
def auth_change_password(
    payload: PasswordChangePayload,
    request: Request,
    response: Response,
    session: dict[str, str] = Depends(require_csrf),
) -> dict[str, object]:
    state = request.app.state.runtime
    user = state.users.get(session["username"])
    if not user or not verify_password(user.password_hash, payload.current_password):
        raise ImsAppError(code="AUTH_REQUIRED", message="目前密碼驗證失敗", status_code=401)
    user.password_hash = hash_password(payload.new_password)
    state.sessions.pop(session["session_id"], None)
    new_session = _issue_session(request, response, user.username)
    state.append_audit("AUTH_PASSWORD_CHANGED", user.username, "owner_account", "變更密碼並輪換 Session")
    return ok_response(request, {"password_changed": True, **new_session})
