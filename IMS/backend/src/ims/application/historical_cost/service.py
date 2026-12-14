"""MOD-16 Historical Buy-Cost Comparison & ECharts Series Builder (FR-006)."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from ims.domain.calculation import LotComparisonResult, calculate_lot_comparison
from ims.domain.models.core import ValueStatus
from ims.domain.ports.repositories import Environment
from ims.infrastructure.persistence.models import (
    HistoricalQuoteModel,
    LatestQuoteModel,
    TaxLotModel,
    TransactionModel,
)


@dataclass(frozen=True)
class TradeMarker:
    trade_date: str
    tx_type: str
    unit_price: Decimal | None
    quantity: Decimal


@dataclass(frozen=True)
class HistoricalCostReport:
    instrument_id: str
    date_from: str
    date_to: str
    current_price: Decimal | None
    lot_comparisons: list[LotComparisonResult]
    price_series: list[dict[str, str | None]]
    trade_markers: list[TradeMarker]


def resolve_date_range(
    range_code: str,
    as_of: date,
    *,
    date_from: str | None = None,
    date_to: str | None = None,
) -> tuple[str, str]:
    code = range_code.upper()
    if code == "CUSTOM" and date_from and date_to:
        return date_from, date_to
    days_map = {"1D": 1, "1W": 7, "1M": 30, "3M": 90, "1Y": 365}
    delta = days_map.get(code, 365)
    start = as_of - timedelta(days=delta)
    return start.isoformat(), as_of.isoformat()


class HistoricalCostService:
    def __init__(self, session: Session, environment: Environment) -> None:
        self._session = session
        self._env = environment

    def build_report(
        self,
        *,
        account_id: str,
        instrument_id: str,
        range_code: str = "1Y",
        as_of_date: str | None = None,
        date_from: str | None = None,
        date_to: str | None = None,
        current_price_override: Decimal | None = None,
    ) -> HistoricalCostReport:
        as_of = date.fromisoformat(as_of_date) if as_of_date else date.today()
        start_str, end_str = resolve_date_range(range_code, as_of, date_from=date_from, date_to=date_to)

        quote = self._session.get(LatestQuoteModel, instrument_id)
        current_price = current_price_override if current_price_override is not None else (quote.last_price if quote else None)

        lots = list(
            self._session.execute(
                select(TaxLotModel)
                .where(
                    TaxLotModel.environment == self._env,
                    TaxLotModel.account_id == account_id,
                    TaxLotModel.instrument_id == instrument_id,
                )
                .order_by(TaxLotModel.acquired_at_utc.asc())
            )
            .scalars()
            .all()
        )

        comparisons = [
            calculate_lot_comparison(
                acquired_date=lot.acquired_date,
                as_of_date=end_str,
                original_unit_price=lot.original_unit_price,
                cost_per_share=lot.cost_per_share,
                original_quantity=lot.original_quantity,
                remaining_quantity=lot.remaining_quantity,
                remaining_cost_basis=lot.remaining_cost_basis,
                current_price=current_price,
                cost_status=ValueStatus(lot.cost_basis_status)
                if lot.cost_basis_status in {s.value for s in ValueStatus}
                else ValueStatus.UNKNOWN,
            )
            for lot in lots
        ]

        bars = list(
            self._session.execute(
                select(HistoricalQuoteModel)
                .where(
                    HistoricalQuoteModel.instrument_id == instrument_id,
                    HistoricalQuoteModel.timeframe == "1D",
                    HistoricalQuoteModel.trade_date >= start_str,
                    HistoricalQuoteModel.trade_date <= end_str,
                )
                .order_by(HistoricalQuoteModel.trade_date.asc())
            )
            .scalars()
            .all()
        )
        price_series = [
            {
                "trade_date": b.trade_date,
                "close_price": format(b.close_price, "f"),
                "open_price": format(b.open_price, "f") if b.open_price is not None else None,
                "high_price": format(b.high_price, "f") if b.high_price is not None else None,
                "low_price": format(b.low_price, "f") if b.low_price is not None else None,
            }
            for b in bars
        ]

        txs = list(
            self._session.execute(
                select(TransactionModel)
                .where(
                    TransactionModel.environment == self._env,
                    TransactionModel.account_id == account_id,
                    TransactionModel.instrument_id == instrument_id,
                    TransactionModel.is_voided == 0,
                    TransactionModel.trade_date >= start_str,
                    TransactionModel.trade_date <= end_str,
                )
                .order_by(TransactionModel.effective_at_utc.asc())
            )
            .scalars()
            .all()
        )
        markers = [
            TradeMarker(
                trade_date=t.trade_date,
                tx_type=t.tx_type,
                unit_price=t.unit_price,
                quantity=abs(t.quantity_delta),
            )
            for t in txs
        ]

        return HistoricalCostReport(
            instrument_id=instrument_id,
            date_from=start_str,
            date_to=end_str,
            current_price=current_price,
            lot_comparisons=comparisons,
            price_series=price_series,
            trade_markers=markers,
        )
