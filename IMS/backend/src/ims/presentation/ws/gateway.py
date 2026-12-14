"""WebSocket Hub supporting channel subscriptions, quote-batch coalescing & desktop agent routing."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Protocol

VALID_CHANNELS: frozenset[str] = frozenset(
    {"quotes", "orders", "executions", "portfolio", "notifications", "health"}
)


class _Sink(Protocol):
    def send_json_sync(self, payload: dict[str, Any]) -> None: ...


@dataclass
class _ClientRecord:
    client_id: str
    sink: _Sink
    channels: set[str] = field(default_factory=set)


class WebSocketHub:
    """In-process WebSocket pub/sub hub with quote coalescing buffer."""

    def __init__(self) -> None:
        self._clients: dict[str, _ClientRecord] = {}
        self._quote_buffer: dict[str, dict[str, Any]] = {}

    def register(self, client_id: str, sink: _Sink, channels: set[str] | None = None) -> None:
        subs = (channels or set()) & VALID_CHANNELS
        self._clients[client_id] = _ClientRecord(client_id=client_id, sink=sink, channels=set(subs))

    def unregister(self, client_id: str) -> None:
        self._clients.pop(client_id, None)

    def subscribe(self, client_id: str, channel: str) -> None:
        if channel not in VALID_CHANNELS:
            raise ValueError(f"Invalid channel: {channel}")
        if client_id in self._clients:
            self._clients[client_id].channels.add(channel)

    def buffer_quote(self, instrument_id: str, quote_payload: dict[str, Any]) -> None:
        """Coalesce rapid quote updates per instrument before flushing as quote.batch."""
        self._quote_buffer[instrument_id] = quote_payload

    def flush_quote_batch(self) -> int:
        if not self._quote_buffer:
            return 0
        items = list(self._quote_buffer.values())
        self._quote_buffer.clear()
        return self.broadcast("quotes", {"type": "quote.batch", "items": items})

    def broadcast(self, channel: str, message: dict[str, Any]) -> int:
        delivered = 0
        dead: list[str] = []
        for cid, rec in list(self._clients.items()):
            if channel not in rec.channels:
                continue
            try:
                rec.sink.send_json_sync(message)
                delivered += 1
            except Exception:  # noqa: BLE001
                dead.append(cid)
        for cid in dead:
            self._clients.pop(cid, None)
        return delivered
