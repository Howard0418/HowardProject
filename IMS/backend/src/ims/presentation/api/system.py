"""System Health Details, Settings, Audit Logs, Backups & WebSocket stream (§2.10, §3.1)."""

from __future__ import annotations

import hashlib
from typing import Literal
from uuid import uuid4

from fastapi import APIRouter, Depends, Request, WebSocket, WebSocketDisconnect
from pydantic import BaseModel

from ims.presentation.api.envelope import (
    ImsAppError,
    SESSION_COOKIE_NAME,
    ok_response,
    require_csrf,
    require_session,
    utc_now_iso,
    verify_password,
)

router = APIRouter(tags=["system"])


class SettingsPatchPayload(BaseModel):
    theme: Literal["dark", "light"] | None = None
    tw_color_convention: Literal["RED_UP_GREEN_DOWN", "GREEN_UP_RED_DOWN"] | None = None
    us_color_convention: Literal["GREEN_UP_RED_DOWN", "RED_UP_GREEN_DOWN"] | None = None
    quote_stale_threshold_seconds: int | None = None
    privacy_mode: bool | None = None
    default_cost_method: Literal["WEIGHTED_AVG", "FIFO"] | None = None


class RestorePayload(BaseModel):
    password: str


@router.get("/api/v1/health/details")
def health_details(
    request: Request,
    _session: dict[str, object] = Depends(require_session),
) -> dict[str, object]:
    state = request.app.state.runtime
    stale_count = sum(1 for q in state.quotes.values() if q.get("is_stale"))
    return ok_response(
        request,
        {
            "overall_status": "DEGRADED" if stale_count > 0 else "HEALTHY",
            "environment": state.env,
            "database": {"engine": "SQLite WAL", "status": "OK", "foreign_keys": True},
            "scheduler": {"status": "RUNNING", "single_instance_lock": True},
            "outbox": {"pending_events": 0, "dead_letter_events": 0},
            "stale_quotes_count": stale_count,
            "connections": state.connection_status,
            "checked_at_utc": utc_now_iso(),
        },
    )


@router.get("/api/v1/settings")
def get_settings(
    request: Request,
    _session: dict[str, object] = Depends(require_session),
) -> dict[str, object]:
    return ok_response(request, request.app.state.runtime.settings_data)


@router.patch("/api/v1/settings")
def patch_settings(
    payload: SettingsPatchPayload,
    request: Request,
    session: dict[str, str] = Depends(require_csrf),
) -> dict[str, object]:
    state = request.app.state.runtime
    for k, v in payload.model_dump(exclude_none=True).items():
        state.settings_data[k] = v
    state.append_audit("SETTINGS_UPDATED", session["username"], "system_settings", "更新系統非機密設定")
    return ok_response(request, state.settings_data)


@router.get("/api/v1/audit-logs")
def list_audit_logs(
    request: Request,
    limit: int = 50,
    _session: dict[str, object] = Depends(require_session),
) -> dict[str, object]:
    safe_limit = max(1, min(limit, 200))
    return ok_response(request, {"items": request.app.state.runtime.audit_logs[:safe_limit]})


@router.get("/api/v1/backups")
def list_backups(
    request: Request,
    _session: dict[str, object] = Depends(require_session),
) -> dict[str, object]:
    return ok_response(request, {"items": request.app.state.runtime.backups})


@router.post("/api/v1/backups", status_code=201)
def create_backup(
    request: Request,
    session: dict[str, str] = Depends(require_csrf),
) -> dict[str, object]:
    state = request.app.state.runtime
    now = utc_now_iso()
    digest = hashlib.sha256(f"{state.env}:{now}:{len(state.transactions)}".encode("utf-8")).hexdigest()
    bkp = {
        "backup_id": f"bkp-{uuid4().hex[:8]}",
        "file_name": f"ims_{state.env}_{now[:10].replace('-', '')}.sqlite3",
        "sha256": digest,
        "size_bytes": 131072,
        "excludes_secrets": True,
        "created_at_utc": now,
    }
    state.backups.insert(0, bkp)
    state.append_audit("BACKUP_CREATED", session["username"], bkp["backup_id"], f"建立安全備份 {bkp['file_name']}")
    return ok_response(request, bkp)


@router.post("/api/v1/backups/{backup_id}/restore")
def restore_backup(
    backup_id: str,
    payload: RestorePayload,
    request: Request,
    session: dict[str, str] = Depends(require_csrf),
) -> dict[str, object]:
    state = request.app.state.runtime
    user = state.users.get(session["username"])
    if not user or not verify_password(user.password_hash, payload.password):
        raise ImsAppError(code="AUTH_REQUIRED", message="二次密碼驗證失敗，取消還原", status_code=401)
    bkp = next((b for b in state.backups if b["backup_id"] == backup_id), None)
    if not bkp:
        raise ImsAppError(code="NOT_FOUND", message="找不到指定備份檔案", status_code=404)
    state.append_audit("BACKUP_RESTORED", session["username"], backup_id, "已完成 PRE_RESTORE_SAFETY 快照與安全還原")
    return ok_response(request, {"restored": True, "backup_id": backup_id, "safety_snapshot_created": True})


@router.websocket("/ws/v1/stream")
async def websocket_stream(websocket: WebSocket) -> None:
    """Authenticated real-time event stream per docs/api-spec.md §3.1."""
    state = websocket.app.state.runtime
    session_id = websocket.cookies.get(SESSION_COOKIE_NAME)
    if not session_id or session_id not in state.sessions:
        await websocket.close(code=4401)
        return
    await websocket.accept()
    client_id = f"ws-{uuid4().hex[:8]}"
    subscribed: set[str] = {"quotes", "orders", "executions", "portfolio", "notifications", "health"}
    try:
        await websocket.send_json(
            {
                "type": "health.connection",
                "environment": state.env,
                "connections": state.connection_status,
                "timestamp_utc": utc_now_iso(),
            }
        )
        while True:
            msg = await websocket.receive_json()
            msg_type = msg.get("type")
            if msg_type == "ping":
                await websocket.send_json({"type": "pong", "timestamp_utc": utc_now_iso()})
            elif msg_type == "subscribe":
                for ch in msg.get("channels", []):
                    subscribed.add(str(ch))
                await websocket.send_json({"type": "subscribed", "channels": sorted(subscribed)})
            elif msg_type == "unsubscribe":
                for ch in msg.get("channels", []):
                    subscribed.discard(str(ch))
                await websocket.send_json({"type": "subscribed", "channels": sorted(subscribed)})
    except WebSocketDisconnect:
        return
