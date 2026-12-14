"""MockMarketDataAdapter: Deterministic TW & US quotes, delayed/stale/partial-exchange simulation."""

from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal
from typing import Any

from ims.domain.models.core import (
    ExchangeScope,
    FreshnessStatus,
    HistoricalBar,
    MarketSession,
    QuoteSnapshot,
)


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


class MockMarketDataAdapter:
    adapter_name = "MockMarketDataAdapter"
    source_name = "MOCK_QUOTE"

    def __init__(self) -> None:
        self._connected = False
        self._quotes: dict[tuple[str, str], QuoteSnapshot] = {}
        self._history: dict[tuple[str, str], list[HistoricalBar]] = {}

    def connect(self) -> bool:
        self._connected = True
        return True

    def disconnect(self) -> None:
        self._connected = False

    def get_capabilities(self) -> dict[str, Any]:
        return {
            "adapter": self.adapter_name,
            "is_realtime": False,
            "environment": "mock",
            "exchange_scope": "MOCK",
            "supports_historical": True,
        }

    def seed_defaults(self) -> None:
        now = _utc_now()
        self.set_quote(
            market_code="TWSE",
            symbol="2330",
            currency="TWD",
            last_price=Decimal("1250"),
            prev_close=Decimal("1230"),
            volume=Decimal("28500000"),
            freshness_status="MOCK",
            exchange_scope="MOCK",
            market_session="REGULAR",
            quote_time_utc=now,
        )
        self.set_quote(
            market_code="TWSE",
            symbol="0050",
            currency="TWD",
            last_price=Decimal("192.5"),
            prev_close=Decimal("190.0"),
            volume=Decimal("12000000"),
            freshness_status="DELAYED",
            delay_seconds=1200,
            exchange_scope="MOCK",
            market_session="REGULAR",
            quote_time_utc=now,
        )
        self.set_quote(
            market_code="NYSE",
            symbol="VOO",
            currency="USD",
            last_price=Decimal("520.00"),
            prev_close=Decimal("515.00"),
            volume=Decimal("3200000"),
            freshness_status="MOCK",
            exchange_scope="PARTIAL_EXCHANGE_IEX",
            market_session="REGULAR",
            quote_time_utc=now,
        )
        self._history[("TWSE", "2330")] = [
            HistoricalBar("TWSE", "2330", "1D", "2026-01-05", Decimal("995"), Decimal("1005"), Decimal("990"), Decimal("1000"), Decimal("20000000"), "TWD", self.source_name, now),
            HistoricalBar("TWSE", "2330", "1D", "2026-02-05", Decimal("1090"), Decimal("1110"), Decimal("1085"), Decimal("1100"), Decimal("22000000"), "TWD", self.source_name, now),
            HistoricalBar("TWSE", "2330", "1D", "2026-03-05", Decimal("1190"), Decimal("1210"), Decimal("1185"), Decimal("1200"), Decimal("25000000"), "TWD", self.source_name, now),
        ]

    def set_quote(
        self,
        *,
        market_code: str,
        symbol: str,
        currency: str,
        last_price: Decimal,
        prev_close: Decimal | None = None,
        volume: Decimal | None = None,
        freshness_status: FreshnessStatus = "MOCK",
        delay_seconds: int | None = None,
        exchange_scope: ExchangeScope = "MOCK",
        market_session: MarketSession = "REGULAR",
        quote_time_utc: str | None = None,
        received_at_utc: str | None = None,
    ) -> QuoteSnapshot:
        if freshness_status == "REALTIME":
            raise ValueError("MockMarketDataAdapter prohibits REALTIME freshness_status.")
        now = received_at_utc or _utc_now()
        change_amt = (last_price - prev_close) if prev_close is not None else None
        change_pct = (
            ((change_amt / prev_close) * Decimal("100"))
            if (change_amt is not None and prev_close is not None and prev_close > 0)
            else None
        )
        snap = QuoteSnapshot(
            environment="mock",
            market_code=market_code,
            symbol=symbol,
            source=self.source_name,
            exchange_scope=exchange_scope,
            currency=currency,
            last_price=last_price,
            open_price=prev_close,
            high_price=last_price,
            low_price=prev_close or last_price,
            prev_close_price=prev_close,
            change_amount=change_amt,
            change_pct=change_pct,
            volume=volume,
            freshness_status=freshness_status,
            delay_seconds=delay_seconds,
            market_session=market_session,
            trade_date=now[:10],
            quote_time_utc=quote_time_utc or now,
            received_at_utc=now,
        )
        self._quotes[(market_code, symbol)] = snap
        return snap

    def get_quote(self, market_code: str, symbol: str) -> QuoteSnapshot | None:
        if not self._connected:
            raise ConnectionError("MockMarketDataAdapter is disconnected")
        return self._quotes.get((market_code, symbol))

    def get_historical_ohlcv(self, market_code: str, symbol: str, timeframe: str = "1D") -> list[HistoricalBar]:
        if not self._connected:
            raise ConnectionError("MockMarketDataAdapter is disconnected")
        return [bar for bar in self._history.get((market_code, symbol), []) if bar.timeframe == timeframe]
