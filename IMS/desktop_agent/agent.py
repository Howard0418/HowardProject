"""IMS Windows User-Session Desktop Notification Agent (Session 0 Isolation Bridge)."""

from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any, Callable
from urllib.parse import urlparse


@dataclass(frozen=True)
class ToastPayload:
    delivery_id: str
    title: str
    body: str
    priority: str = "NORMAL"


ToastPresenter = Callable[[ToastPayload], bool]


def validate_localhost_ws_url(ws_url: str) -> None:
    """Restrict Desktop Agent connection strictly to local loopback (127.0.0.1 / localhost)."""
    parsed = urlparse(ws_url)
    if parsed.scheme not in {"ws", "wss"}:
        raise ValueError(f"Unsupported scheme: {parsed.scheme}")
    if parsed.hostname not in {"127.0.0.1", "localhost"}:
        raise ValueError(f"Desktop Agent only permits localhost loopback connections, got: {parsed.hostname}")


def compute_reconnect_backoff(consecutive_failures: int, *, base_seconds: int = 5, max_seconds: int = 120) -> int:
    if consecutive_failures <= 0:
        return base_seconds
    return min(base_seconds * (2 ** (consecutive_failures - 1)), max_seconds)


class DesktopNotificationAgent:
    """Handles authenticated desktop.toast messages from IMS Core and returns desktop.toast.ack."""

    def __init__(self, ws_url: str, shared_secret: str, presenter: ToastPresenter) -> None:
        validate_localhost_ws_url(ws_url)
        if not shared_secret.strip():
            raise ValueError("shared_secret is required for Desktop Agent authentication.")
        self.ws_url = ws_url
        self._shared_secret = shared_secret
        self._presenter = presenter

    def build_auth_headers(self) -> dict[str, str]:
        return {"X-IMS-Desktop-Agent-Secret": self._shared_secret}

    def handle_frame(self, raw_frame: str) -> str | None:
        """Process a single incoming JSON frame and return an ACK JSON frame if applicable."""
        data: dict[str, Any] = json.loads(raw_frame)
        if data.get("type") != "desktop.toast":
            return None
        delivery_id = str(data.get("delivery_id", "")).strip()
        title = str(data.get("title", "")).strip()
        body = str(data.get("body", "")).strip()
        if not delivery_id or not title:
            raise ValueError("Invalid desktop.toast payload: delivery_id and title are required.")
        payload = ToastPayload(
            delivery_id=delivery_id,
            title=title,
            body=body,
            priority=str(data.get("priority", "NORMAL")),
        )
        ok = self._presenter(payload)
        return json.dumps(
            {
                "type": "desktop.toast.ack",
                "delivery_id": delivery_id,
                "displayed": bool(ok),
            },
            ensure_ascii=False,
        )
