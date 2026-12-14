"""Unified External Adapter Ports (STRICTLY READ-ONLY Broker Contract)."""

from __future__ import annotations

from typing import Any, Protocol

from ims.domain.models.core import (
    BrokerPositionSnapshot,
    DeliveryResult,
    ExchangeRateSnapshot,
    ExecutionEvent,
    HistoricalBar,
    NotificationMessage,
    OrderSnapshot,
    QuoteSnapshot,
)


class BrokerAdapterPort(Protocol):
    """STRICTLY READ-ONLY broker port. Order placement/modify/cancel are permanently prohibited."""

    adapter_name: str
    read_only_verified: str

    def connect(self) -> bool: ...
    def disconnect(self) -> None: ...
    def health_check(self) -> dict[str, Any]: ...
    def fetch_orders(self, account_id: str) -> list[OrderSnapshot]: ...
    def fetch_executions(self, account_id: str, since_cursor: str | None = None) -> tuple[list[ExecutionEvent], str | None]: ...
    def fetch_positions(self, account_id: str) -> list[BrokerPositionSnapshot]: ...


class MarketDataAdapterPort(Protocol):
    adapter_name: str

    def connect(self) -> bool: ...
    def disconnect(self) -> None: ...
    def get_capabilities(self) -> dict[str, Any]: ...
    def get_quote(self, market_code: str, symbol: str) -> QuoteSnapshot | None: ...
    def get_historical_ohlcv(self, market_code: str, symbol: str, timeframe: str = "1D") -> list[HistoricalBar]: ...


class NotificationAdapterPort(Protocol):
    channel_code: str

    def supports_delivery_receipt(self) -> bool: ...
    def check_health(self) -> dict[str, Any]: ...
    def send(self, message: NotificationMessage) -> DeliveryResult: ...


class ExchangeRateAdapterPort(Protocol):
    adapter_name: str

    def get_latest_rate(self, base_currency: str, quote_currency: str) -> ExchangeRateSnapshot | None: ...
    def get_historical_rate(
        self, base_currency: str, quote_currency: str, rate_date: str
    ) -> ExchangeRateSnapshot | None: ...


class TradeImportAdapterPort(Protocol):
    source_type: str

    def parse(self, raw_payload: bytes | str | dict[str, Any], account_id: str, environment: str) -> list[ExecutionEvent]: ...
