"""MOD-10 Execution Monitoring Service (Flow A: Dedup -> Ledger -> Partial Fill -> Portfolio -> Outbox)."""

from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import datetime, timezone
from decimal import Decimal, localcontext
from uuid import uuid4

from sqlalchemy import select
from sqlalchemy.orm import Session

from ims.application.events import OutboxService
from ims.application.portfolio import PortfolioService
from ims.application.transactions import TransactionService
from ims.domain.models.core import ExecutionEvent
from ims.domain.ports.repositories import Environment
from ims.infrastructure.persistence.models import (
    ExecutionCorrectionModel,
    ExecutionModel,
    OrderModel,
    TransactionModel,
)


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


@dataclass(frozen=True)
class ExecutionIngestResult:
    inserted: bool
    duplicate: bool
    execution_id: str | None = None
    order_status: str | None = None


class ExecutionMonitoringService:
    def __init__(self, session: Session, environment: Environment, outbox: OutboxService) -> None:
        self._session = session
        self._env = environment
        self._outbox = outbox
        self._tx_service = TransactionService(session, environment)
        self._portfolio_service = PortfolioService(session, environment)

    def _recompute_order_fills(self, order: OrderModel) -> None:
        fills = list(
            self._session.execute(
                select(ExecutionModel).where(
                    ExecutionModel.environment == self._env,
                    ExecutionModel.order_id == order.id,
                    ExecutionModel.is_superseded == 0,
                )
            )
            .scalars()
            .all()
        )
        with localcontext() as ctx:
            ctx.prec = 28
            total_qty = sum((f.quantity for f in fills), Decimal("0"))
            total_gross = sum((f.gross_amount for f in fills), Decimal("0"))
            order.filled_quantity = total_qty
            order.avg_filled_price = (total_gross / total_qty) if total_qty > 0 else None
            if total_qty >= order.order_quantity and order.order_quantity > 0:
                order.status = "FILLED"
            elif total_qty > 0:
                order.status = "PARTIALLY_FILLED"
            order.updated_at_utc = _utc_now()
        self._session.flush()

    def ingest_execution(
        self,
        event: ExecutionEvent,
        *,
        instrument_id: str,
        order_id: str | None = None,
        import_batch_id: str | None = None,
    ) -> ExecutionIngestResult:
        if event.environment != self._env:
            raise ValueError("ExecutionEvent environment mismatch.")

        # 1. Deduplication check
        dup = self._session.execute(
            select(ExecutionModel.id).where(
                ExecutionModel.environment == self._env,
                ExecutionModel.account_id == event.account_id,
                ExecutionModel.source == event.source,
                ExecutionModel.external_execution_id == event.external_execution_id,
            )
        ).scalar_one_or_none()
        if dup is not None:
            return ExecutionIngestResult(inserted=False, duplicate=True, execution_id=dup)

        # Resolve order_id if external_order_id provided
        linked_order: OrderModel | None = None
        if order_id is not None:
            linked_order = self._session.get(OrderModel, order_id)
        elif event.external_order_id is not None:
            linked_order = self._session.execute(
                select(OrderModel).where(
                    OrderModel.environment == self._env,
                    OrderModel.account_id == event.account_id,
                    OrderModel.external_order_id == event.external_order_id,
                )
            ).scalar_one_or_none()

        now = _utc_now()
        exec_id = str(uuid4())
        row = ExecutionModel(
            id=exec_id,
            environment=self._env,
            account_id=event.account_id,
            order_id=linked_order.id if linked_order else None,
            instrument_id=instrument_id,
            import_batch_id=import_batch_id,
            source=event.source,
            external_execution_id=event.external_execution_id,
            side=event.side,
            price=event.price,
            quantity=event.quantity,
            gross_amount=event.gross_amount,
            fee_amount=event.fee_amount,
            fee_status=event.fee_status,
            tax_amount=event.tax_amount,
            tax_status=event.tax_status,
            currency=event.currency,
            trade_date=event.trade_date,
            settlement_date=event.settlement_date,
            executed_at_utc=event.executed_at_utc,
            received_at_utc=event.received_at_utc,
            is_superseded=0,
            created_at_utc=now,
        )
        self._session.add(row)
        self._session.flush()

        # 2. Accumulate partial fills on order if linked
        if linked_order is not None:
            self._recompute_order_fills(linked_order)

        # 3. Record immutable ledger transaction
        qty_delta = event.quantity if event.side == "BUY" else -event.quantity
        self._tx_service.record_transaction(
            account_id=event.account_id,
            instrument_id=instrument_id,
            tx_type=event.side,
            quantity_delta=qty_delta,
            unit_price=event.price,
            fee_amount=event.fee_amount,
            fee_status=event.fee_status,
            tax_amount=event.tax_amount,
            tax_status=event.tax_status,
            currency=event.currency,
            trade_date=event.trade_date,
            effective_at_utc=event.executed_at_utc,
            execution_id=exec_id,
        )

        # 4. Rebuild portfolio (independent WAC & FIFO)
        pos = self._portfolio_service.rebuild_position(account_id=event.account_id, instrument_id=instrument_id)

        # 5. Enqueue reliable Outbox events in same DB transaction
        is_partial = linked_order is not None and linked_order.status == "PARTIALLY_FILLED"
        self._outbox.enqueue_in_tx(
            self._session,
            event_type="ExecutionReceived",
            aggregate_key=f"{event.account_id}:{instrument_id}",
            idempotency_key=f"exec:{event.account_id}:{event.source}:{event.external_execution_id}",
            source="MOD-10",
            payload={
                "execution_id": exec_id,
                "account_id": event.account_id,
                "instrument_id": instrument_id,
                "symbol": event.symbol,
                "side": event.side,
                "price": format(event.price, "f"),
                "quantity": format(event.quantity, "f"),
                "gross_amount": format(event.gross_amount, "f"),
                "currency": event.currency,
                "is_partial_fill": is_partial,
                "external_execution_id": event.external_execution_id,
            },
            occurred_at_utc=event.executed_at_utc,
        )
        self._outbox.enqueue_in_tx(
            self._session,
            event_type="PositionUpdated",
            aggregate_key=f"{event.account_id}:{instrument_id}",
            idempotency_key=f"pos_upd:{exec_id}",
            source="MOD-15",
            payload={
                "account_id": event.account_id,
                "instrument_id": instrument_id,
                "holding_quantity": format(pos.holding_quantity, "f"),
            },
        )
        self._session.flush()
        return ExecutionIngestResult(
            inserted=True,
            duplicate=False,
            execution_id=exec_id,
            order_status=linked_order.status if linked_order else None,
        )

    def correct_execution(
        self,
        original_execution_id: str,
        *,
        correction_type: str = "FEE_FINALIZE",
        new_price: Decimal | None = None,
        new_quantity: Decimal | None = None,
        new_fee_amount: Decimal | None = None,
        new_fee_status: str | None = None,
        new_tax_amount: Decimal | None = None,
        new_tax_status: str | None = None,
        reason: str = "EXECUTION_CORRECTION",
    ) -> ExecutionCorrectionModel:
        """Non-destructively supersede an execution, log before/after snapshot, and rebuild position."""
        orig = self._session.get(ExecutionModel, original_execution_id)
        if orig is None or orig.environment != self._env:
            raise ValueError(f"Execution not found: {original_execution_id}")

        before = {
            "price": format(orig.price, "f"),
            "quantity": format(orig.quantity, "f"),
            "fee_amount": format(orig.fee_amount, "f") if orig.fee_amount is not None else None,
            "fee_status": orig.fee_status,
            "tax_amount": format(orig.tax_amount, "f") if orig.tax_amount is not None else None,
            "tax_status": orig.tax_status,
        }

        price = new_price if new_price is not None else orig.price
        qty = new_quantity if new_quantity is not None else orig.quantity
        fee = new_fee_amount if new_fee_amount is not None else orig.fee_amount
        fee_st = new_fee_status if new_fee_status is not None else orig.fee_status
        tax = new_tax_amount if new_tax_amount is not None else orig.tax_amount
        tax_st = new_tax_status if new_tax_status is not None else orig.tax_status

        now = _utc_now()
        orig.is_superseded = 1
        orig_tx = self._session.execute(
            select(TransactionModel).where(TransactionModel.execution_id == orig.id)
        ).scalar_one_or_none()
        if orig_tx is not None:
            orig_tx.is_voided = 1

        repl_id = str(uuid4())
        repl = ExecutionModel(
            id=repl_id,
            environment=self._env,
            account_id=orig.account_id,
            order_id=orig.order_id,
            instrument_id=orig.instrument_id,
            import_batch_id=orig.import_batch_id,
            source=orig.source,
            external_execution_id=f"{orig.external_execution_id}#CORR-{repl_id[:8]}",
            side=orig.side,
            price=price,
            quantity=qty,
            gross_amount=price * qty,
            fee_amount=fee,
            fee_status=fee_st,
            tax_amount=tax,
            tax_status=tax_st,
            currency=orig.currency,
            trade_date=orig.trade_date,
            settlement_date=orig.settlement_date,
            executed_at_utc=orig.executed_at_utc,
            received_at_utc=now,
            is_superseded=0,
            created_at_utc=now,
        )
        self._session.add(repl)
        self._session.flush()

        self._tx_service.record_transaction(
            account_id=repl.account_id,
            instrument_id=repl.instrument_id,
            tx_type=repl.side,
            quantity_delta=repl.quantity if repl.side == "BUY" else -repl.quantity,
            unit_price=repl.price,
            fee_amount=repl.fee_amount,
            fee_status=repl.fee_status,
            tax_amount=repl.tax_amount,
            tax_status=repl.tax_status,
            currency=repl.currency,
            trade_date=repl.trade_date,
            effective_at_utc=repl.executed_at_utc,
            execution_id=repl.id,
            notes=f"Corrected from {orig.id}: {reason}",
        )

        if orig.order_id:
            ord_row = self._session.get(OrderModel, orig.order_id)
            if ord_row:
                self._recompute_order_fills(ord_row)

        self._portfolio_service.rebuild_position(account_id=orig.account_id, instrument_id=orig.instrument_id)

        after = {
            "price": format(price, "f"),
            "quantity": format(qty, "f"),
            "fee_amount": format(fee, "f") if fee is not None else None,
            "fee_status": fee_st,
            "tax_amount": format(tax, "f") if tax is not None else None,
            "tax_status": tax_st,
        }
        corr = ExecutionCorrectionModel(
            id=str(uuid4()),
            original_execution_id=orig.id,
            replacement_execution_id=repl.id,
            correction_type=correction_type,
            before_snapshot_json=json.dumps(before),
            after_snapshot_json=json.dumps(after),
            reason=reason,
            occurred_at_utc=now,
            received_at_utc=now,
        )
        self._session.add(corr)
        self._outbox.enqueue_in_tx(
            self._session,
            event_type="ExecutionCorrected",
            aggregate_key=f"{orig.account_id}:{orig.instrument_id}",
            idempotency_key=f"exec_corr:{corr.id}",
            source="MOD-10",
            payload={"original_execution_id": orig.id, "replacement_execution_id": repl.id, "reason": reason},
        )
        self._session.flush()
        return corr
