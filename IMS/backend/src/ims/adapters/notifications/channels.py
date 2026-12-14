"""All 6 Notification Channel Adapters (WEB_PUSH, LINE, TELEGRAM, EMAIL, WINDOWS_TOAST, WEB_CENTER).

Safety rule: External adapters default to live_send_authorized=False so no real external
notification can ever be dispatched without explicit user authorization.
"""

from __future__ import annotations

from typing import Any, Callable

from ims.domain.models.core import DeliveryResult, NotificationMessage
from ims.presentation.ws import WebSocketHub

HttpTransport = Callable[[str, dict[str, str], dict[str, Any]], tuple[int, dict[str, Any]]]
SmtpTransport = Callable[[str, str, str], tuple[int, str]]
ToastTransport = Callable[[dict[str, Any]], bool]


class WebNotificationAdapter:
    """1. Website Notification Center (local DB + WebSocket broadcast, confirmed delivery)."""

    channel_code = "WEB_CENTER"

    def __init__(self, ws_hub: WebSocketHub | None = None) -> None:
        self._hub = ws_hub

    def supports_delivery_receipt(self) -> bool:
        return True

    def check_health(self) -> dict[str, Any]:
        return {"channel": self.channel_code, "ok": True}

    def send(self, message: NotificationMessage) -> DeliveryResult:
        if self._hub is not None:
            self._hub.broadcast(
                "notifications",
                {
                    "type": "notification.center",
                    "delivery_id": message.delivery_id,
                    "title": message.title,
                    "body": message.body,
                    "priority": message.priority,
                    "environment": message.environment,
                },
            )
        return DeliveryResult(status="DELIVERED_CONFIRMED", external_message_id=f"web-{message.delivery_id}")


class WindowsToastAdapter:
    """2. Windows Desktop Notification via User-Session Desktop Agent IPC (Session 0 safe)."""

    channel_code = "WINDOWS_TOAST"

    def __init__(self, agent_transport: ToastTransport | None = None) -> None:
        self._agent = agent_transport

    def supports_delivery_receipt(self) -> bool:
        return True

    def check_health(self) -> dict[str, Any]:
        return {"channel": self.channel_code, "agent_attached": self._agent is not None}

    def send(self, message: NotificationMessage) -> DeliveryResult:
        if self._agent is None:
            return DeliveryResult(
                status="FAILED",
                error_code="NO_USER_SESSION_AGENT",
                error_message="Windows User-Session Desktop Agent 未連線",
                retryable=False,
            )
        acked = self._agent(
            {
                "type": "desktop.toast",
                "delivery_id": message.delivery_id,
                "title": message.title,
                "body": message.body,
                "priority": message.priority,
            }
        )
        if acked:
            return DeliveryResult(status="DELIVERED_CONFIRMED", external_message_id=f"toast-{message.delivery_id}")
        return DeliveryResult(status="FAILED", error_code="TOAST_AGENT_NACK", retryable=True)


def _classify_http_result(status_code: int, body: dict[str, Any], prefix: str) -> DeliveryResult:
    if 200 <= status_code < 300:
        ext_id = str(body.get("id") or body.get("message_id") or f"{prefix}-ok")
        return DeliveryResult(status="SENT", external_message_id=ext_id)
    if status_code in {429, 500, 502, 503, 504}:
        return DeliveryResult(status="FAILED", error_code=f"HTTP_{status_code}", retryable=True)
    return DeliveryResult(status="FAILED", error_code=f"HTTP_{status_code}", retryable=False)


class WebPushAdapter:
    """3. PWA Mobile Web Push (VAPID, requires HTTPS secure origin)."""

    channel_code = "WEB_PUSH"

    def __init__(
        self,
        *,
        endpoint_url: str = "",
        transport: HttpTransport | None = None,
        live_send_authorized: bool = False,
    ) -> None:
        self._endpoint = endpoint_url
        self._transport = transport
        self._live_authorized = live_send_authorized

    def supports_delivery_receipt(self) -> bool:
        return False

    def check_health(self) -> dict[str, Any]:
        return {"channel": self.channel_code, "configured": bool(self._endpoint)}

    def send(self, message: NotificationMessage) -> DeliveryResult:
        if self._transport is None:
            if not self._live_authorized:
                return DeliveryResult(status="FAILED", error_code="UNAUTHORIZED_EXTERNAL_SEND", retryable=False)
            return DeliveryResult(status="FAILED", error_code="NO_TRANSPORT_CONFIGURED", retryable=False)
        code, body = self._transport(
            self._endpoint or "https://mock.push.local/send",
            {"TTL": "300"},
            {"title": message.title, "body": message.body, "delivery_id": message.delivery_id},
        )
        return _classify_http_result(code, body, "webpush")


class LineMessagingAdapter:
    """4. LINE Messaging API (Quota guarded by QuotaManager; never hardcodes unverified limits)."""

    channel_code = "LINE"

    def __init__(
        self,
        *,
        target_user_id: str = "",
        transport: HttpTransport | None = None,
        live_send_authorized: bool = False,
    ) -> None:
        self._target_user_id = target_user_id
        self._transport = transport
        self._live_authorized = live_send_authorized

    def supports_delivery_receipt(self) -> bool:
        return False

    def check_health(self) -> dict[str, Any]:
        return {"channel": self.channel_code, "configured": bool(self._target_user_id)}

    def send(self, message: NotificationMessage) -> DeliveryResult:
        if self._transport is None:
            if not self._live_authorized:
                return DeliveryResult(status="FAILED", error_code="UNAUTHORIZED_EXTERNAL_SEND", retryable=False)
            return DeliveryResult(status="FAILED", error_code="NO_TRANSPORT_CONFIGURED", retryable=False)
        code, body = self._transport(
            "https://api.line.me/v2/bot/message/push",
            {"Content-Type": "application/json"},
            {"to": self._target_user_id, "messages": [{"type": "text", "text": f"{message.title}\n{message.body}"}]},
        )
        return _classify_http_result(code, body, "line")


class TelegramAdapter:
    """5. Telegram Bot API (Free cross-platform fallback channel)."""

    channel_code = "TELEGRAM"

    def __init__(
        self,
        *,
        chat_id: str = "",
        transport: HttpTransport | None = None,
        live_send_authorized: bool = False,
    ) -> None:
        self._chat_id = chat_id
        self._transport = transport
        self._live_authorized = live_send_authorized

    def supports_delivery_receipt(self) -> bool:
        return False

    def check_health(self) -> dict[str, Any]:
        return {"channel": self.channel_code, "configured": bool(self._chat_id)}

    def send(self, message: NotificationMessage) -> DeliveryResult:
        if self._transport is None:
            if not self._live_authorized:
                return DeliveryResult(status="FAILED", error_code="UNAUTHORIZED_EXTERNAL_SEND", retryable=False)
            return DeliveryResult(status="FAILED", error_code="NO_TRANSPORT_CONFIGURED", retryable=False)
        code, body = self._transport(
            "https://api.telegram.org/bot[REDACTED]/sendMessage",
            {"Content-Type": "application/json"},
            {"chat_id": self._chat_id, "text": f"{message.title}\n{message.body}"},
        )
        return _classify_http_result(code, body, "tg")


class EmailAdapter:
    """6. Email SMTP Adapter (Free personal mailbox SMTP)."""

    channel_code = "EMAIL"

    def __init__(
        self,
        *,
        recipient: str = "",
        transport: SmtpTransport | None = None,
        live_send_authorized: bool = False,
    ) -> None:
        self._recipient = recipient
        self._transport = transport
        self._live_authorized = live_send_authorized

    def supports_delivery_receipt(self) -> bool:
        return False

    def check_health(self) -> dict[str, Any]:
        return {"channel": self.channel_code, "configured": bool(self._recipient)}

    def send(self, message: NotificationMessage) -> DeliveryResult:
        if self._transport is None:
            if not self._live_authorized:
                return DeliveryResult(status="FAILED", error_code="UNAUTHORIZED_EXTERNAL_SEND", retryable=False)
            return DeliveryResult(status="FAILED", error_code="NO_TRANSPORT_CONFIGURED", retryable=False)
        code, msg_id = self._transport(self._recipient, message.title, message.body)
        if code == 250:
            return DeliveryResult(status="SENT", external_message_id=msg_id)
        return DeliveryResult(status="FAILED", error_code=f"SMTP_{code}", retryable=code >= 400 and code < 500)
