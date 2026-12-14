"""Shared alert configuration loader (read-only, shared with NetGuard via shared_alerts.env).

Strictly follows AGENTS.md:
- Never hardcodes tokens or chat IDs.
- Never enables live external sending unless explicitly authorized.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from ims.adapters.notifications.channels import HttpTransport, TelegramAdapter

DEFAULT_SHARED_ENV_PATH = (
    Path(__file__).resolve().parents[5].parent / "shared_alerts.env"
)


@dataclass(frozen=True)
class SharedAlertConfig:
    telegram_bot_token: str = ""
    telegram_chat_id: str = ""
    telegram_enabled: bool = False
    desktop_notify_enabled: bool = True


def _parse_env_file(path: Path) -> dict[str, str]:
    values: dict[str, str] = {}
    if not path.is_file():
        return values
    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        values[k.strip()] = v.strip().strip('"').strip("'")
    return values


def _as_bool(raw: str, default: bool = False) -> bool:
    if not raw:
        return default
    return raw.strip().lower() in {"1", "true", "yes", "on"}


def load_shared_alert_config(env_path: Path | None = None) -> SharedAlertConfig:
    """Load shared Telegram & desktop notification config from environment or shared_alerts.env."""
    file_vals = _parse_env_file(env_path or DEFAULT_SHARED_ENV_PATH)

    def get_val(key: str, default: str = "") -> str:
        return os.getenv(key, file_vals.get(key, default)).strip()

    return SharedAlertConfig(
        telegram_bot_token=get_val("TELEGRAM_BOT_TOKEN"),
        telegram_chat_id=get_val("TELEGRAM_CHAT_ID"),
        telegram_enabled=_as_bool(get_val("SHARED_TELEGRAM_ENABLED"), default=False),
        desktop_notify_enabled=_as_bool(get_val("SHARED_DESKTOP_NOTIFY_ENABLED"), default=True),
    )


def create_shared_telegram_adapter(
    *,
    env_path: Path | None = None,
    transport: HttpTransport | None = None,
    live_send_authorized: bool = False,
) -> TelegramAdapter:
    """Build an IMS TelegramAdapter pre-populated with shared_alerts.env chat_id."""
    cfg = load_shared_alert_config(env_path=env_path)
    return TelegramAdapter(
        chat_id=cfg.telegram_chat_id,
        transport=transport,
        live_send_authorized=live_send_authorized and cfg.telegram_enabled,
    )
