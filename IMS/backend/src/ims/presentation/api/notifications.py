"""Notification Rules, Channels, Free Quotas, Center & Test endpoints (§2.9)."""

from __future__ import annotations

from typing import Literal
from uuid import uuid4

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, Field

from ims.presentation.api.envelope import ImsAppError, ok_response, require_csrf, require_session, utc_now_iso

router = APIRouter(prefix="/api/v1/notifications", tags=["notifications"])

RULE_TYPES: tuple[str, ...] = (
    "EXECUTION_FILLED",
    "EXECUTION_PARTIAL",
    "ORDER_SUBMITTED",
    "ORDER_CANCELLED",
    "ORDER_REJECTED",
    "PRICE_ABOVE",
    "PRICE_BELOW",
    "PCT_CHANGE_UP",
    "PCT_CHANGE_DOWN",
    "UNREALIZED_PNL_ABOVE",
    "UNREALIZED_PNL_BELOW",
    "RETURN_PCT_ABOVE",
    "RETURN_PCT_BELOW",
    "COST_GAP_ABOVE",
    "COST_GAP_BELOW",
    "DIVIDEND_EX_DATE_REMINDER",
    "DIVIDEND_PAID",
    "QUOTE_STALE",
    "CONNECTION_LOST",
    "FREE_QUOTA_WARNING",
)


class RuleCreatePayload(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    rule_type: str
    symbol: str = "*"
    threshold: str | None = None
    priority: Literal["LOW", "NORMAL", "HIGH", "CRITICAL"] = "NORMAL"
    cooldown_seconds: int = Field(default=300, ge=0)
    quiet_hours_bypass: bool = False
    privacy_mask: bool = False
    channels: list[str] = Field(default_factory=lambda: ["WEB"])
    enabled: bool = True


class RulePatchPayload(BaseModel):
    name: str | None = None
    threshold: str | None = None
    priority: Literal["LOW", "NORMAL", "HIGH", "CRITICAL"] | None = None
    cooldown_seconds: int | None = None
    quiet_hours_bypass: bool | None = None
    privacy_mask: bool | None = None
    channels: list[str] | None = None
    enabled: bool | None = None


class ChannelPatchPayload(BaseModel):
    channel: Literal["WEB", "WINDOWS_TOAST", "WEB_PUSH", "LINE", "TELEGRAM", "EMAIL"]
    enabled: bool | None = None
    secret_value: str | None = None  # Stored securely, NEVER echoed back


class QuotaPatchPayload(BaseModel):
    channel: Literal["LINE", "TELEGRAM", "EMAIL"]
    monthly_limit: int | None = Field(default=None, ge=0)
    warning_threshold_pct: int | None = Field(default=None, ge=1, le=100)
    exhausted_action: Literal["STOP", "FALLBACK"] | None = None
    fallback_channel: Literal["WEB", "WINDOWS_TOAST", "WEB_PUSH", "TELEGRAM", "EMAIL"] | None = None


class WebPushSubscribePayload(BaseModel):
    endpoint: str = Field(min_length=8)
    keys: dict[str, str] = Field(default_factory=dict)
    device_label: str = "Browser PWA"


class TestNotificationPayload(BaseModel):
    channel: Literal["WEB", "WINDOWS_TOAST", "WEB_PUSH", "LINE", "TELEGRAM", "EMAIL"] = "WEB"
    message: str = "測試通知訊息"


@router.get("/rules")
def list_rules(
    request: Request,
    _session: dict[str, object] = Depends(require_session),
) -> dict[str, object]:
    return ok_response(
        request,
        {
            "supported_rule_types": list(RULE_TYPES),
            "items": request.app.state.runtime.notification_rules,
        },
    )


@router.post("/rules", status_code=201)
def create_rule(
    payload: RuleCreatePayload,
    request: Request,
    session: dict[str, str] = Depends(require_csrf),
) -> dict[str, object]:
    if payload.rule_type not in RULE_TYPES:
        raise ImsAppError(code="VALIDATION_ERROR", message=f"不支援的通知規則類型：{payload.rule_type}", status_code=422)
    rule = {
        "rule_id": f"rule-{uuid4().hex[:8]}",
        **payload.model_dump(),
    }
    request.app.state.runtime.notification_rules.insert(0, rule)
    request.app.state.runtime.append_audit("NOTIFICATION_RULE_CREATED", session["username"], rule["rule_id"], f"新增規則 {rule['name']}")
    return ok_response(request, rule)


@router.patch("/rules/{rule_id}")
def patch_rule(
    rule_id: str,
    payload: RulePatchPayload,
    request: Request,
    session: dict[str, str] = Depends(require_csrf),
) -> dict[str, object]:
    state = request.app.state.runtime
    rule = next((r for r in state.notification_rules if r["rule_id"] == rule_id), None)
    if not rule:
        raise ImsAppError(code="NOT_FOUND", message="找不到指定通知規則", status_code=404)
    for k, v in payload.model_dump(exclude_none=True).items():
        rule[k] = v
    state.append_audit("NOTIFICATION_RULE_UPDATED", session["username"], rule_id, "更新通知規則")
    return ok_response(request, rule)


@router.delete("/rules/{rule_id}")
def delete_rule(
    rule_id: str,
    request: Request,
    session: dict[str, str] = Depends(require_csrf),
) -> dict[str, object]:
    state = request.app.state.runtime
    before = len(state.notification_rules)
    state.notification_rules = [r for r in state.notification_rules if r["rule_id"] != rule_id]
    if len(state.notification_rules) == before:
        raise ImsAppError(code="NOT_FOUND", message="找不到指定通知規則", status_code=404)
    state.append_audit("NOTIFICATION_RULE_DELETED", session["username"], rule_id, "刪除通知規則")
    return ok_response(request, {"deleted": True, "rule_id": rule_id})


@router.get("/channels")
def list_channels(
    request: Request,
    _session: dict[str, object] = Depends(require_session),
) -> dict[str, object]:
    return ok_response(request, {"items": request.app.state.runtime.notification_channels})


@router.patch("/channels")
def patch_channel(
    payload: ChannelPatchPayload,
    request: Request,
    session: dict[str, str] = Depends(require_csrf),
) -> dict[str, object]:
    state = request.app.state.runtime
    ch = next((c for c in state.notification_channels if c["channel"] == payload.channel), None)
    if not ch:
        raise ImsAppError(code="NOT_FOUND", message="找不到指定通知管道", status_code=404)
    if payload.enabled is not None:
        ch["enabled"] = payload.enabled
    if payload.secret_value:
        # Never store or echo plaintext secret in response or logs
        ch["has_secret"] = True
    state.append_audit("NOTIFICATION_CHANNEL_UPDATED", session["username"], payload.channel, "更新通知管道設定（機密已遮罩）")
    return ok_response(request, ch)


@router.get("/quotas")
def list_quotas(
    request: Request,
    _session: dict[str, object] = Depends(require_session),
) -> dict[str, object]:
    return ok_response(request, {"items": request.app.state.runtime.notification_quotas})


@router.patch("/quotas")
def patch_quota(
    payload: QuotaPatchPayload,
    request: Request,
    session: dict[str, str] = Depends(require_csrf),
) -> dict[str, object]:
    state = request.app.state.runtime
    q = next((item for item in state.notification_quotas if item["channel"] == payload.channel), None)
    if not q:
        raise ImsAppError(code="NOT_FOUND", message="找不到指定配額設定", status_code=404)
    if payload.monthly_limit is not None:
        q["monthly_limit"] = payload.monthly_limit
        q["remaining_count"] = max(0, payload.monthly_limit - q["used_count"])
    if payload.warning_threshold_pct is not None:
        q["warning_threshold_pct"] = payload.warning_threshold_pct
    if payload.exhausted_action is not None:
        q["exhausted_action"] = payload.exhausted_action
    if payload.fallback_channel is not None:
        q["fallback_channel"] = payload.fallback_channel
    state.append_audit("NOTIFICATION_QUOTA_UPDATED", session["username"], payload.channel, "更新免費額度控管上限")
    return ok_response(request, q)


@router.get("/history")
def list_history(
    request: Request,
    _session: dict[str, object] = Depends(require_session),
) -> dict[str, object]:
    return ok_response(request, {"items": request.app.state.runtime.notification_history})


@router.post("/{delivery_id}/read")
def mark_read(
    delivery_id: str,
    request: Request,
    _session: dict[str, str] = Depends(require_csrf),
) -> dict[str, object]:
    state = request.app.state.runtime
    item = next((n for n in state.notification_history if n["delivery_id"] == delivery_id), None)
    if not item:
        raise ImsAppError(code="NOT_FOUND", message="找不到指定通知紀錄", status_code=404)
    item["is_read"] = True
    return ok_response(request, item)


@router.post("/web-push/subscribe", status_code=201)
def subscribe_web_push(
    payload: WebPushSubscribePayload,
    request: Request,
    session: dict[str, str] = Depends(require_csrf),
) -> dict[str, object]:
    sub = {
        "subscription_id": f"wps-{uuid4().hex[:8]}",
        "device_label": payload.device_label,
        "endpoint_masked": payload.endpoint[:24] + "...",
        "created_at_utc": utc_now_iso(),
    }
    request.app.state.runtime.web_push_subscriptions.append(sub)
    request.app.state.runtime.append_audit("WEB_PUSH_SUBSCRIBED", session["username"], sub["subscription_id"], "註冊 PWA Web Push 訂閱")
    return ok_response(request, sub)


@router.post("/test")
def send_test_notification(
    payload: TestNotificationPayload,
    request: Request,
    session: dict[str, str] = Depends(require_csrf),
) -> dict[str, object]:
    state = request.app.state.runtime
    prefix = "[MOCK] " if state.env == "mock" else ""
    if state.env != "mock" and payload.channel in {"LINE", "TELEGRAM", "EMAIL"}:
        raise ImsAppError(
            code="FORBIDDEN_OP",
            message="真實外部通知未經人工授權禁止發送",
            status_code=403,
        )
    delivery = {
        "delivery_id": f"ntf-{uuid4().hex[:8]}",
        "rule_type": "TEST_NOTIFICATION",
        "channel": payload.channel,
        "priority": "NORMAL",
        "title": f"{prefix}IMS 測試通知（{payload.channel}）",
        "body": f"{prefix}{payload.message}（Mock Adapter 測試，無真實外部送出）",
        "status": "DELIVERED_CONFIRMED" if payload.channel == "WEB" else "SENT",
        "is_read": False,
        "created_at_utc": utc_now_iso(),
    }
    state.notification_history.insert(0, delivery)
    state.append_audit("NOTIFICATION_TEST", session["username"], delivery["delivery_id"], f"觸發 {payload.channel} 測試通知")
    return ok_response(request, delivery)
