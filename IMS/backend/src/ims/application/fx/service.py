"""MOD-06 Exchange Rate Service (Multi-currency with explicit UNKNOWN on missing rates)."""

from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal
from uuid import uuid4

from sqlalchemy import select
from sqlalchemy.orm import Session

from ims.domain.calculation.core import FORMULA_VERSION
from ims.domain.models.core import ExactResult
from ims.domain.ports.adapters import ExchangeRateAdapterPort
from ims.infrastructure.persistence.models import ExchangeRateModel


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


class ExchangeRateService:
    def __init__(self, session: Session, adapter: ExchangeRateAdapterPort | None = None) -> None:
        self._session = session
        self._adapter = adapter

    def record_manual_rate(
        self,
        *,
        base_currency: str,
        quote_currency: str,
        rate_date: str,
        rate: Decimal,
        source: str = "MANUAL",
    ) -> ExchangeRateModel:
        if rate <= 0:
            raise ValueError("Exchange rate must be > 0")
        now = _utc_now()
        model = ExchangeRateModel(
            id=str(uuid4()),
            base_currency=base_currency.upper(),
            quote_currency=quote_currency.upper(),
            rate=rate,
            rate_type="MANUAL",
            source=source,
            rate_date=rate_date,
            observed_at_utc=now,
            received_at_utc=now,
        )
        self._session.add(model)
        self._session.flush()
        return model

    def get_latest_rate(self, base_currency: str, quote_currency: str) -> ExactResult:
        b, q = base_currency.upper(), quote_currency.upper()
        if b == q:
            return ExactResult.actual(Decimal("1"), FORMULA_VERSION)
        row = self._session.execute(
            select(ExchangeRateModel)
            .where(ExchangeRateModel.base_currency == b, ExchangeRateModel.quote_currency == q)
            .order_by(ExchangeRateModel.rate_date.desc())
            .limit(1)
        ).scalar_one_or_none()
        if row is not None:
            return ExactResult.actual(row.rate, FORMULA_VERSION)
        if self._adapter is not None:
            snap = self._adapter.get_latest_rate(b, q)
            if snap is not None:
                return ExactResult.actual(snap.rate, FORMULA_VERSION)
        return ExactResult.unknown(f"MISSING_FX_RATE:{b}/{q}", FORMULA_VERSION)
