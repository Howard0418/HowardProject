"""MOD-09 Read-Only Order Monitoring Service & Immutable Status History."""

from __future__ import annotations

from datetime import datetime, timezone
from uuid import uuid4

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ims.application.events import OutboxService
from ims.domain.models.core import OrderSnapshot
from ims.domain.ports.repositories import Environment
from ims.infrastructure.persistence.models import OrderModel, OrderStatusHistoryModel


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


class OrderMonitoringService:
    """Strictly read-only order monitor; never places, modifies, or cancels orders."""

    def __init__(self, session: Session, environment: Environment, outbox: OutboxService) -> None:
        self._session = session
        self._env = environment
        self._outbox = outbox

    def upsert_order(self, snapshot: OrderSnapshot, instrument_id: str) -> OrderModel:
        if snapshot.environment != self._env:
            raise ValueError("OrderSnapshot environment mismatch.")

        existing = self._session.execute(
            select(OrderModel).where(
                OrderModel.environment == self._env,
                OrderModel.account_id == snapshot.account_id,
                OrderModel.source == snapshot.source,
                OrderModel.external_order_id == snapshot.external_order_id,
            )
        ).scalar_one_or_none()

        now = _utc_now()
        prev_status: str | None = None
        status_changed = False

        if existing is None:
            order = OrderModel(
                id=str(uuid4()),
                environment=self._env,
                account_id=snapshot.account_id,
                instrument_id=instrument_id,
                source=snapshot.source,
                external_order_id=snapshot.external_order_id,
                side=snapshot.side,
                order_price=snapshot.order_price,
                order_quantity=snapshot.order_quantity,
                filled_quantity=snapshot.filled_quantity,
                avg_filled_price=snapshot.avg_filled_price,
                currency=snapshot.currency,
                status=snapshot.status,
                trade_date=snapshot.trade_date,
                ordered_at_utc=snapshot.ordered_at_utc,
                received_at_utc=snapshot.received_at_utc,
                updated_at_utc=now,
            )
            self._session.add(order)
            self._session.flush()
            status_changed = True
        else:
            order = existing
            prev_status = order.status
            if order.status != snapshot.status or order.filled_quantity != snapshot.filled_quantity:
                order.status = snapshot.status
                order.filled_quantity = snapshot.filled_quantity
                order.avg_filled_price = snapshot.avg_filled_price
                order.updated_at_utc = now
                status_changed = True
                self._session.flush()

        if status_changed:
            max_seq = self._session.execute(
                select(func.coalesce(func.max(OrderStatusHistoryModel.sequence_no), 0)).where(
                    OrderStatusHistoryModel.order_id == order.id
                )
            ).scalar_one()
            seq = int(max_seq) + 1
            self._session.add(
                OrderStatusHistoryModel(
                    id=str(uuid4()),
                    order_id=order.id,
                    sequence_no=seq,
                    previous_status=prev_status,
                    new_status=order.status,
                    filled_quantity_snapshot=order.filled_quantity,
                    reason=snapshot.reason,
                    source=snapshot.source,
                    occurred_at_utc=snapshot.ordered_at_utc,
                    received_at_utc=snapshot.received_at_utc,
                )
            )
            self._outbox.enqueue_in_tx(
                self._session,
                event_type="OrderUpdated",
                aggregate_key=f"{order.account_id}:{order.id}",
                idempotency_key=f"order:{order.id}:seq:{seq}",
                source="MOD-09",
                payload={
                    "order_id": order.id,
                    "account_id": order.account_id,
                    "instrument_id": order.instrument_id,
                    "external_order_id": order.external_order_id,
                    "previous_status": prev_status,
                    "new_status": order.status,
                    "filled_quantity": format(order.filled_quantity, "f"),
                },
            )
            self._session.flush()
        return order

    def get_order_history(self, order_id: str) -> list[OrderStatusHistoryModel]:
        stmt = (
            select(OrderStatusHistoryModel)
            .where(OrderStatusHistoryModel.order_id == order_id)
            .order_by(OrderStatusHistoryModel.sequence_no.asc())
        )
        return list(self._session.execute(stmt).scalars().all())
