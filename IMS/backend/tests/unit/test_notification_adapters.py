from ims.adapters.notifications import (
    EmailAdapter,
    LineMessagingAdapter,
    TelegramAdapter,
    WebNotificationAdapter,
    WebPushAdapter,
    WindowsToastAdapter,
)
from ims.domain.models.core import NotificationMessage
from ims.presentation.ws import WebSocketHub


def _msg(channel: str) -> NotificationMessage:
    return NotificationMessage(
        delivery_id="d-1",
        environment="mock",
        channel_code=channel,
        title="[MOCK] [IMS] 買進成交 2330",
        body="詳情請查看 IMS",
        priority="CRITICAL",
        is_privacy_masked=True,
    )


def test_all_six_notification_adapters_with_mock_transports() -> None:
    # 1. WebNotificationAdapter -> DELIVERED_CONFIRMED
    hub = WebSocketHub()
    web = WebNotificationAdapter(hub)
    assert web.supports_delivery_receipt() is True
    assert web.send(_msg("WEB_CENTER")).status == "DELIVERED_CONFIRMED"

    # 2. WindowsToastAdapter -> DELIVERED_CONFIRMED when agent connected, FAILED when absent
    assert WindowsToastAdapter(None).send(_msg("WINDOWS_TOAST")).error_code == "NO_USER_SESSION_AGENT"
    toast_received: list[dict[str, object]] = []
    toast = WindowsToastAdapter(lambda payload: (toast_received.append(payload) or True))
    assert toast.send(_msg("WINDOWS_TOAST")).status == "DELIVERED_CONFIRMED"
    assert len(toast_received) == 1

    # 3. WebPushAdapter -> SENT (201) and non-retryable FAILED (410 Gone)
    wp_ok = WebPushAdapter(endpoint_url="https://mock/push", transport=lambda u, h, b: (201, {"id": "wp-1"}))
    assert wp_ok.supports_delivery_receipt() is False
    assert wp_ok.send(_msg("WEB_PUSH")).status == "SENT"
    wp_gone = WebPushAdapter(endpoint_url="https://mock/push", transport=lambda u, h, b: (410, {}))
    res_gone = wp_gone.send(_msg("WEB_PUSH"))
    assert res_gone.status == "FAILED" and res_gone.retryable is False

    # 4. LineMessagingAdapter -> SENT (200) and retryable FAILED (429)
    line_ok = LineMessagingAdapter(target_user_id="U123", transport=lambda u, h, b: (200, {"id": "ln-1"}))
    assert line_ok.send(_msg("LINE")).status == "SENT"
    line_429 = LineMessagingAdapter(target_user_id="U123", transport=lambda u, h, b: (429, {}))
    assert line_429.send(_msg("LINE")).retryable is True

    # 5. TelegramAdapter -> SENT (200)
    tg = TelegramAdapter(chat_id="999", transport=lambda u, h, b: (200, {"message_id": "tg-9"}))
    assert tg.send(_msg("TELEGRAM")).status == "SENT"

    # 6. EmailAdapter -> SENT (250)
    mail = EmailAdapter(recipient="test@example.local", transport=lambda to, s, b: (250, "smtp-1"))
    assert mail.send(_msg("EMAIL")).status == "SENT"


def test_external_adapters_block_unauthorized_live_sends() -> None:
    for adapter in (WebPushAdapter(), LineMessagingAdapter(), TelegramAdapter(), EmailAdapter()):
        res = adapter.send(_msg(adapter.channel_code))
        assert res.status == "FAILED"
        assert res.error_code == "UNAUTHORIZED_EXTERNAL_SEND"
        assert res.retryable is False
