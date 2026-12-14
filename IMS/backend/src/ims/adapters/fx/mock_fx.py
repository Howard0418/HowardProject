"""MockExchangeRateAdapter: Deterministic TWD/USD rates with explicit None for missing rates."""

from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal

from ims.domain.models.core import ExchangeRateSnapshot


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


class MockExchangeRateAdapter:
    adapter_name = "MockExchangeRateAdapter"
    source_name = "MOCK_FX"

    def __init__(self) -> None:
        self._rates: dict[tuple[str, str, str], ExchangeRateSnapshot] = {}

    def set_rate(self, base_currency: str, quote_currency: str, rate_date: str, rate: Decimal) -> ExchangeRateSnapshot:
        now = _utc_now()
        snap = ExchangeRateSnapshot(
            base_currency=base_currency.upper(),
            quote_currency=quote_currency.upper(),
            rate=rate,
            rate_type="MOCK",
            source=self.source_name,
            rate_date=rate_date,
            observed_at_utc=now,
            received_at_utc=now,
        )
        self._rates[(snap.base_currency, snap.quote_currency, rate_date)] = snap
        return snap

    def seed_defaults(self) -> None:
        self.set_rate("USD", "TWD", "2026-01-05", Decimal("31.0000"))
        self.set_rate("USD", "TWD", "2026-12-03", Decimal("32.0000"))

    def get_latest_rate(self, base_currency: str, quote_currency: str) -> ExchangeRateSnapshot | None:
        b, q = base_currency.upper(), quote_currency.upper()
        if b == q:
            now = _utc_now()
            return ExchangeRateSnapshot(b, q, Decimal("1"), "MOCK", self.source_name, now[:10], now, now)
        matches = [snap for (kb, kq, _), snap in self._rates.items() if kb == b and kq == q]
        if not matches:
            return None
        return max(matches, key=lambda s: s.rate_date)

    def get_historical_rate(
        self, base_currency: str, quote_currency: str, rate_date: str
    ) -> ExchangeRateSnapshot | None:
        b, q = base_currency.upper(), quote_currency.upper()
        if b == q:
            now = _utc_now()
            return ExchangeRateSnapshot(b, q, Decimal("1"), "MOCK", self.source_name, rate_date, now, now)
        return self._rates.get((b, q, rate_date))
