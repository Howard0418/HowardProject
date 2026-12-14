"""Unit tests for IMS shared_alerts.env configuration loader."""

from __future__ import annotations

from pathlib import Path

from ims.adapters.notifications.shared_config import (
    create_shared_telegram_adapter,
    load_shared_alert_config,
)


def test_load_shared_alert_config_from_file(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.delenv("TELEGRAM_BOT_TOKEN", raising=False)
    monkeypatch.delenv("TELEGRAM_CHAT_ID", raising=False)
    monkeypatch.delenv("SHARED_TELEGRAM_ENABLED", raising=False)
    monkeypatch.delenv("SHARED_DESKTOP_NOTIFY_ENABLED", raising=False)

    env_file = tmp_path / "shared_alerts.env"
    env_file.write_text(
        "\n".join(
            [
                "# comment",
                "TELEGRAM_BOT_TOKEN=demo_token_123",
                "TELEGRAM_CHAT_ID=987654321",
                "SHARED_TELEGRAM_ENABLED=true",
                "SHARED_DESKTOP_NOTIFY_ENABLED=false",
            ]
        ),
        encoding="utf-8",
    )

    cfg = load_shared_alert_config(env_path=env_file)
    assert cfg.telegram_bot_token == "demo_token_123"
    assert cfg.telegram_chat_id == "987654321"
    assert cfg.telegram_enabled is True
    assert cfg.desktop_notify_enabled is False

    adapter = create_shared_telegram_adapter(env_path=env_file, live_send_authorized=False)
    assert adapter.check_health() == {"channel": "TELEGRAM", "configured": True}
