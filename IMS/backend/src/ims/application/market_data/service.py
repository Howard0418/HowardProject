"""MOD-11 Market Data Service (Flow B: Validation -> Cache & Storage -> Incremental P&L -> Stale Detection)."""

from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from ims.application.events import OutboxService
from ims.domain.calculation import (
    calculate_market_value,
    calculate_unrealized_pnl,
    calculate_unrealized_return_pct,
)
from ims.domain.models.core import QuoteSnapshot, ValueStatus
from ims.domain.ports.repositories import Environment
from ims.infrastructure.cache import BoundedQuoteCache
from ims.infrastructure.calendar import get_market_session
from ims.infrastructure.persistence.models import InstrumentModel, LatestQuoteModel, PositionModel


def _parse_utc(ts: str) -> datetime:
    return datetime.fromisoformat(ts.replace("Z", "+00:00")).astimezone(timezone.utc)


def _fmt_utc(dt: datetime) -> str:
    return dt.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")


class MarketDataService:
    def __init__(
        self,
        session: Session,
        environment: Environment,
        outbox: OutboxService,
        cache: BoundedQuoteCache,
    ) -> None:
        self._session = session
        self._env = environment
        self._outbox = outbox
        self._cache = cache

    def ingest_quote(self, snapshot: QuoteSnapshot, instrument_id: str) -> tuple[LatestQuoteModel, int]:
        """Store quote in cache + DB and incrementally recalculate P&L for holding positions."""
        if snapshot.environment != self._env:
            raise ValueError("QuoteSnapshot environment mismatch.")
        if self._env == "mock" and snapshot.freshness_status == "REALTIME":
            raise ValueError("Mock environment quotes cannot be labeled REALTIME.")

        self._cache.put(instrument_id, snapshot)
        row = self._session.get(LatestQuoteModel, instrument_id)
        if row is None:
            row = LatestQuoteModel(
                instrument_id=instrument_id,
                environment=self._env,
                source=snapshot.source,
                exchange_scope=snapshot.exchange_scope,
                currency=snapshot.currency,
                received_at_utc=snapshot.received_at_utc,
            )
            self._session.add(row)

        row.source = snapshot.source
        row.exchange_scope = snapshot.exchange_scope
        row.last_price = snapshot.last_price
        row.open_price = snapshot.open_price
        row.high_price = snapshot.high_price
        row.low_price = snapshot.low_price
        row.prev_close_price = snapshot.prev_close_price
        row.change_amount = snapshot.change_amount
        row.change_pct = snapshot.change_pct
        row.volume = snapshot.volume
        row.currency = snapshot.currency
        row.freshness_status = snapshot.freshness_status
        row.delay_seconds = snapshot.delay_seconds
        row.market_session = snapshot.market_session
        row.is_stale = 0
        row.trade_date = snapshot.trade_date
        row.quote_time_utc = snapshot.quote_time_utc
        row.received_at_utc = snapshot.received_at_utc

        updated_positions = 0
        if snapshot.last_price is not None:
            positions = list(
                self._session.execute(
                    select(PositionModel).where(
                        PositionModel.environment == self._env,
                        PositionModel.instrument_id == instrument_id,
                    )
                )
                .scalars()
                .all()
            )
            for pos in positions:
                if pos.holding_quantity <= 0:
                    continue
                mv = calculate_market_value(snapshot.last_price, pos.holding_quantity)
                pos.latest_price = snapshot.last_price
                pos.market_value = mv.value
                pos.quote_updated_at_utc = snapshot.quote_time_utc or snapshot.received_at_utc

                wac_status = ValueStatus.ACTUAL if pos.wac_remaining_cost is not None else ValueStatus.UNKNOWN
                wac_upnl = calculate_unrealized_pnl(mv, pos.wac_remaining_cost, wac_status)
                wac_uret = calculate_unrealized_return_pct(wac_upnl, pos.wac_remaining_cost, wac_status)
                pos.wac_unrealized_pnl = wac_upnl.value
                pos.wac_unrealized_return_pct = wac_uret.value

                fifo_status = ValueStatus.ACTUAL if pos.fifo_remaining_cost is not None else ValueStatus.UNKNOWN
                fifo_upnl = calculate_unrealized_pnl(mv, pos.fifo_remaining_cost, fifo_status)
                fifo_uret = calculate_unrealized_return_pct(fifo_upnl, pos.fifo_remaining_cost, fifo_status)
                pos.fifo_unrealized_pnl = fifo_upnl.value
                pos.fifo_unrealized_return_pct = fifo_uret.value

                if snapshot.prev_close_price is not None:
                    pos.daily_pnl = (snapshot.last_price - snapshot.prev_close_price) * pos.holding_quantity
                pos.updated_at_utc = snapshot.received_at_utc
                updated_positions += 1

        self._session.flush()
        return row, updated_positions

    def detect_stale_quotes(
        self,
        *,
        now_utc: datetime,
        stale_threshold_seconds: int = 180,
        holidays: set[str] | None = None,
    ) -> list[str]:
        """Mark quotes stale ONLY during REGULAR market session (never false-alarm while CLOSED)."""
        rows = list(
            self._session.execute(
                select(LatestQuoteModel, InstrumentModel)
                .join(InstrumentModel, LatestQuoteModel.instrument_id == InstrumentModel.id)
                .where(LatestQuoteModel.environment == self._env)
            ).all()
        )
        newly_stale: list[str] = []
        now_str = _fmt_utc(now_utc)
        for quote_row, inst_row in rows:
            session_state = get_market_session(inst_row.market_code, now_utc, holidays=holidays)
            quote_row.market_session = session_state
            if session_state != "REGULAR":
                continue
            ref_ts = _parse_utc(quote_row.quote_time_utc or quote_row.received_at_utc)
            age_seconds = (now_utc - ref_ts).total_seconds()
            if age_seconds > stale_threshold_seconds and quote_row.is_stale == 0:
                quote_row.is_stale = 1
                newly_stale.append(inst_row.id)
                self._outbox.enqueue_in_tx(
                    self._session,
                    event_type="QuoteStale",
                    aggregate_key=inst_row.id,
                    idempotency_key=f"quote_stale:{inst_row.id}:{quote_row.received_at_utc}",
                    source="MOD-11",
                    payload={
                        "instrument_id": inst_row.id,
                        "symbol": inst_row.symbol,
                        "market_code": inst_row.market_code,
                        "age_seconds": int(age_seconds),
                        "detected_at_utc": now_str,
                    },
                )
        self._session.flush()
        return newly_stale
