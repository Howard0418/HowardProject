"""MOD-15 Portfolio Management: Independent WAC & FIFO Rebuild + Non-Destructive Broker Reconciliation."""

from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal
from uuid import uuid4

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from ims.application.corporate_actions.service import CorporateActionService
from ims.application.transactions.service import TransactionService
from ims.domain.calculation import (
    FORMULA_VERSION,
    CostLedgerEntry,
    calculate_fifo,
    calculate_weighted_average,
)
from ims.domain.models.core import BrokerPositionSnapshot, FeeTaxStatus
from ims.domain.ports.repositories import Environment
from ims.infrastructure.persistence.models import (
    BrokerReconciliationModel,
    FifoAllocationModel,
    InstrumentModel,
    LatestQuoteModel,
    PositionModel,
    TaxLotModel,
    WeightedAvgCostLedgerModel,
)


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


class PortfolioService:
    def __init__(self, session: Session, environment: Environment) -> None:
        self._session = session
        self._env = environment
        self._tx_service = TransactionService(session, environment)
        self._corp_service = CorporateActionService(session, environment)

    def rebuild_position(
        self,
        *,
        account_id: str,
        instrument_id: str,
        current_price: Decimal | None = None,
    ) -> PositionModel:
        """Deterministically rebuild tax_lots, fifo_allocations, weighted_avg_cost_ledger & positions."""
        instrument = self._session.get(InstrumentModel, instrument_id)
        if instrument is None:
            raise ValueError(f"Instrument not found: {instrument_id}")

        quote = self._session.get(LatestQuoteModel, instrument_id)
        price = current_price if current_price is not None else (quote.last_price if quote else None)
        quote_ts = quote.quote_time_utc if quote else None

        txs = self._tx_service.get_symbol_ledger(account_id, instrument_id)
        actions = self._corp_service.list_actions_for_instrument(instrument_id)

        entries: list[tuple[str, int, CostLedgerEntry]] = []
        for idx, tx in enumerate(txs):
            qty = abs(tx.quantity_delta)
            tx_type = tx.tx_type
            fee_st: FeeTaxStatus = tx.fee_status if tx.fee_status in {"ACTUAL", "ESTIMATED", "UNKNOWN"} else "UNKNOWN"
            tax_st: FeeTaxStatus = tx.tax_status if tx.tax_status in {"ACTUAL", "ESTIMATED", "UNKNOWN"} else "UNKNOWN"
            entries.append(
                (
                    tx.effective_at_utc,
                    idx,
                    CostLedgerEntry(
                        tx_id=tx.id,
                        tx_type=tx_type,  # type: ignore[arg-type]
                        trade_date=tx.trade_date,
                        effective_at_utc=tx.effective_at_utc,
                        quantity=qty,
                        unit_price=tx.unit_price,
                        fee_amount=tx.fee_amount,
                        fee_status=fee_st,
                        tax_amount=tx.tax_amount,
                        tax_status=tax_st,
                    ),
                )
            )

        for act in actions:
            if act.action_type in {"SPLIT", "REVERSE_SPLIT", "STOCK_DIVIDEND"}:
                entries.append(
                    (
                        f"{act.effective_date}T00:00:00.000000Z",
                        -1,
                        CostLedgerEntry(
                            tx_id=f"CA-{act.id}",
                            tx_type="SPLIT_ADJUST",
                            trade_date=act.effective_date,
                            effective_at_utc=f"{act.effective_date}T00:00:00.000000Z",
                            quantity=Decimal("0"),
                            split_ratio_numerator=act.ratio_numerator,
                            split_ratio_denominator=act.ratio_denominator,
                        ),
                    )
                )

        ordered_entries = [item[2] for item in sorted(entries, key=lambda x: (x[0], x[1]))]
        fifo_res = calculate_fifo(ordered_entries, current_price=price)
        wac_res = calculate_weighted_average(ordered_entries, current_price=price)

        now = _utc_now()

        # Clear & rebuild derived tables atomically within caller's transaction
        existing_lot_ids = list(
            self._session.execute(
                select(TaxLotModel.id).where(
                    TaxLotModel.environment == self._env,
                    TaxLotModel.account_id == account_id,
                    TaxLotModel.instrument_id == instrument_id,
                )
            ).scalars().all()
        )
        if existing_lot_ids:
            self._session.execute(
                delete(FifoAllocationModel).where(FifoAllocationModel.tax_lot_id.in_(existing_lot_ids))
            )
            self._session.execute(delete(TaxLotModel).where(TaxLotModel.id.in_(existing_lot_ids)))

        self._session.execute(
            delete(WeightedAvgCostLedgerModel).where(
                WeightedAvgCostLedgerModel.environment == self._env,
                WeightedAvgCostLedgerModel.account_id == account_id,
                WeightedAvgCostLedgerModel.instrument_id == instrument_id,
            )
        )
        self._session.flush()

        lot_id_map: dict[str, str] = {}
        for lot in fifo_res.lots:
            db_lot_id = str(uuid4())
            lot_id_map[lot.lot_id] = db_lot_id
            self._session.add(
                TaxLotModel(
                    id=db_lot_id,
                    environment=self._env,
                    account_id=account_id,
                    instrument_id=instrument_id,
                    open_transaction_id=lot.open_tx_id,
                    acquired_date=lot.acquired_date,
                    acquired_at_utc=lot.acquired_at_utc,
                    original_quantity=lot.original_quantity,
                    adjusted_quantity=lot.adjusted_quantity,
                    remaining_quantity=lot.remaining_quantity,
                    original_unit_price=lot.original_unit_price,
                    total_cost_basis=lot.total_cost_basis,
                    remaining_cost_basis=lot.remaining_cost_basis,
                    cost_per_share=lot.cost_per_share,
                    cost_basis_status=lot.cost_status.value,
                    currency=instrument.currency,
                    is_closed=1 if lot.is_closed else 0,
                    formula_version=FORMULA_VERSION,
                    updated_at_utc=now,
                )
            )
        self._session.flush()

        for alloc in fifo_res.allocations:
            self._session.add(
                FifoAllocationModel(
                    id=str(uuid4()),
                    sell_transaction_id=alloc.sell_tx_id,
                    tax_lot_id=lot_id_map[alloc.lot_id],
                    allocated_quantity=alloc.allocated_quantity,
                    allocated_cost_basis=alloc.allocated_cost_basis.value,
                    proceeds_net=alloc.proceeds_net.value,
                    realized_pnl=alloc.realized_pnl.value,
                    pnl_status=alloc.realized_pnl.status.value,
                    currency=instrument.currency,
                    formula_version=FORMULA_VERSION,
                    calculated_at_utc=now,
                )
            )

        for step in wac_res.steps:
            if step.tx_id.startswith("CA-"):
                continue
            self._session.add(
                WeightedAvgCostLedgerModel(
                    id=str(uuid4()),
                    environment=self._env,
                    account_id=account_id,
                    instrument_id=instrument_id,
                    transaction_id=step.tx_id,
                    effective_at_utc=step.effective_at_utc,
                    qty_after=step.qty_after,
                    total_cost_after=step.total_cost_after.value,
                    avg_unit_cost_after=step.avg_unit_cost_after.value,
                    disposed_cost_basis=step.disposed_cost_basis.value if step.disposed_cost_basis else None,
                    realized_pnl=step.realized_pnl.value if step.realized_pnl else None,
                    calc_status=step.total_cost_after.status.value,
                    currency=instrument.currency,
                    formula_version=FORMULA_VERSION,
                    calculated_at_utc=now,
                )
            )

        pos = self._session.execute(
            select(PositionModel).where(
                PositionModel.environment == self._env,
                PositionModel.account_id == account_id,
                PositionModel.instrument_id == instrument_id,
            )
        ).scalar_one_or_none()
        if pos is None:
            pos = PositionModel(
                id=str(uuid4()),
                environment=self._env,
                account_id=account_id,
                instrument_id=instrument_id,
                currency=instrument.currency,
                formula_version=FORMULA_VERSION,
                updated_at_utc=now,
            )
            self._session.add(pos)

        pos.holding_quantity = wac_res.holding_quantity
        pos.wac_remaining_cost = wac_res.remaining_cost.value
        pos.wac_avg_cost = wac_res.avg_cost.value
        pos.wac_unrealized_pnl = wac_res.unrealized_pnl.value
        pos.wac_unrealized_return_pct = wac_res.unrealized_return_pct.value
        pos.wac_realized_pnl_cum = wac_res.realized_pnl_cum.value

        pos.fifo_remaining_cost = fifo_res.remaining_cost.value
        pos.fifo_avg_cost = fifo_res.avg_cost.value
        pos.fifo_unrealized_pnl = fifo_res.unrealized_pnl.value
        pos.fifo_unrealized_return_pct = fifo_res.unrealized_return_pct.value
        pos.fifo_realized_pnl_cum = fifo_res.realized_pnl_cum.value

        pos.latest_price = price
        pos.market_value = wac_res.market_value.value
        pos.calc_status = wac_res.unrealized_pnl.status.value
        pos.formula_version = FORMULA_VERSION
        pos.quote_updated_at_utc = quote_ts
        pos.updated_at_utc = now
        self._session.flush()
        return pos

    def reconcile_with_broker_snapshot(
        self,
        *,
        account_id: str,
        instrument_id: str,
        broker_snapshot: BrokerPositionSnapshot,
    ) -> BrokerReconciliationModel:
        """Compare broker-reported position vs IMS position without overwriting IMS transactions."""
        pos = self._session.execute(
            select(PositionModel).where(
                PositionModel.environment == self._env,
                PositionModel.account_id == account_id,
                PositionModel.instrument_id == instrument_id,
            )
        ).scalar_one_or_none()

        ims_qty = pos.holding_quantity if pos else Decimal("0")
        ims_wac = pos.wac_avg_cost if pos else None
        qty_diff = broker_snapshot.quantity - ims_qty
        cost_diff = (
            (broker_snapshot.broker_avg_cost - ims_wac)
            if (broker_snapshot.broker_avg_cost is not None and ims_wac is not None)
            else None
        )
        matched = qty_diff == 0 and (cost_diff is None or abs(cost_diff) <= Decimal("0.01"))
        status = "MATCHED" if matched else "MISMATCH"

        if pos is not None:
            pos.broker_reported_quantity = broker_snapshot.quantity
            pos.broker_reported_avg_cost = broker_snapshot.broker_avg_cost
            pos.available_quantity = broker_snapshot.available_quantity
            pos.reconciliation_status = status

        rec = BrokerReconciliationModel(
            id=str(uuid4()),
            environment=self._env,
            account_id=account_id,
            instrument_id=instrument_id,
            ims_quantity=ims_qty,
            broker_quantity=broker_snapshot.quantity,
            quantity_diff=qty_diff,
            ims_wac_cost=ims_wac,
            broker_avg_cost=broker_snapshot.broker_avg_cost,
            cost_diff=cost_diff,
            status=status,
            source=broker_snapshot.source,
            checked_at_utc=_utc_now(),
        )
        self._session.add(rec)
        self._session.flush()
        return rec
