"""MockBrokerAdapter: Strictly read-only synthetic broker simulator for dev & automated tests."""

from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal
from typing import Any

from ims.domain.models.core import (
    BrokerPositionSnapshot,
    ExecutionEvent,
    OrderSnapshot,
)


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


class MockBrokerAdapter:
    """Read-only mock broker supporting deterministic scenarios & cursor backfill."""

    adapter_name = "MockBrokerAdapter"
    source_name = "MOCK_API"
    read_only_verified = "CONFIRMED"

    def __init__(self) -> None:
        self._connected: bool = False
        self._disconnect_error: str | None = None
        self._orders: dict[str, list[OrderSnapshot]] = {}
        self._executions: dict[str, list[ExecutionEvent]] = {}
        self._positions: dict[str, list[BrokerPositionSnapshot]] = {}

    def connect(self) -> bool:
        self._connected = True
        self._disconnect_error = None
        return True

    def disconnect(self) -> None:
        self._connected = False

    def simulate_disconnect(self, reason: str = "SIMULATED_NETWORK_DROP") -> None:
        self._connected = False
        self._disconnect_error = reason

    def health_check(self) -> dict[str, Any]:
        return {
            "adapter": self.adapter_name,
            "connected": self._connected,
            "read_only_verified": self.read_only_verified,
            "environment": "mock",
            "last_error": self._disconnect_error,
        }

    def _require_connected(self) -> None:
        if not self._connected:
            raise ConnectionError(self._disconnect_error or "MockBrokerAdapter is disconnected")

    def seed_synthetic_scenario(self, account_id: str) -> None:
        """Seed deterministic TW + US partial/full/cancelled/rejected orders, executions, and positions."""
        t1 = "2026-12-03T01:05:00.000000Z"
        t2 = "2026-12-03T01:06:00.000000Z"
        t3 = "2026-12-03T01:10:00.000000Z"

        self._orders[account_id] = [
            OrderSnapshot(
                environment="mock",
                account_id=account_id,
                market_code="TWSE",
                symbol="2330",
                source=self.source_name,
                external_order_id="MORD-001",
                side="BUY",
                order_price=Decimal("1000"),
                order_quantity=Decimal("1000"),
                filled_quantity=Decimal("1000"),
                avg_filled_price=Decimal("1000"),
                currency="TWD",
                status="FILLED",
                trade_date="2026-12-03",
                ordered_at_utc=t1,
                received_at_utc=t1,
            ),
            OrderSnapshot(
                environment="mock",
                account_id=account_id,
                market_code="TWSE",
                symbol="0050",
                source=self.source_name,
                external_order_id="MORD-002",
                side="BUY",
                order_price=Decimal("185"),
                order_quantity=Decimal("500"),
                filled_quantity=Decimal("200"),
                avg_filled_price=Decimal("185"),
                currency="TWD",
                status="PARTIALLY_FILLED",
                trade_date="2026-12-03",
                ordered_at_utc=t2,
                received_at_utc=t2,
            ),
            OrderSnapshot(
                environment="mock",
                account_id=account_id,
                market_code="NASDAQ",
                symbol="AAPL",
                source=self.source_name,
                external_order_id="MORD-003",
                side="BUY",
                order_price=Decimal("220"),
                order_quantity=Decimal("2.5"),
                filled_quantity=Decimal("0"),
                avg_filled_price=None,
                currency="USD",
                status="CANCELLED",
                trade_date="2026-12-03",
                ordered_at_utc=t3,
                received_at_utc=t3,
                reason="USER_CANCELLED_IN_MOCK",
            ),
        ]

        self._executions[account_id] = [
            ExecutionEvent(
                environment="mock",
                account_id=account_id,
                market_code="TWSE",
                symbol="2330",
                source=self.source_name,
                external_execution_id="MEXEC-001",
                external_order_id="MORD-001",
                side="BUY",
                price=Decimal("1000"),
                quantity=Decimal("600"),
                gross_amount=Decimal("600000"),
                fee_amount=Decimal("513"),
                fee_status="ACTUAL",
                tax_amount=Decimal("0"),
                tax_status="ACTUAL",
                currency="TWD",
                trade_date="2026-12-03",
                settlement_date="2026-12-05",
                executed_at_utc=t1,
                received_at_utc=t1,
            ),
            ExecutionEvent(
                environment="mock",
                account_id=account_id,
                market_code="TWSE",
                symbol="2330",
                source=self.source_name,
                external_execution_id="MEXEC-002",
                external_order_id="MORD-001",
                side="BUY",
                price=Decimal("1000"),
                quantity=Decimal("400"),
                gross_amount=Decimal("400000"),
                fee_amount=Decimal("342"),
                fee_status="ACTUAL",
                tax_amount=Decimal("0"),
                tax_status="ACTUAL",
                currency="TWD",
                trade_date="2026-12-03",
                settlement_date="2026-12-05",
                executed_at_utc=t2,
                received_at_utc=t2,
            ),
            ExecutionEvent(
                environment="mock",
                account_id=account_id,
                market_code="TWSE",
                symbol="0050",
                source=self.source_name,
                external_execution_id="MEXEC-003",
                external_order_id="MORD-002",
                side="BUY",
                price=Decimal("185"),
                quantity=Decimal("200"),
                gross_amount=Decimal("37000"),
                fee_amount=None,
                fee_status="UNKNOWN",
                tax_amount=Decimal("0"),
                tax_status="ACTUAL",
                currency="TWD",
                trade_date="2026-12-03",
                settlement_date="2026-12-05",
                executed_at_utc=t3,
                received_at_utc=t3,
            ),
        ]

        self._positions[account_id] = [
            BrokerPositionSnapshot(
                environment="mock",
                account_id=account_id,
                market_code="TWSE",
                symbol="2330",
                source=self.source_name,
                quantity=Decimal("1000"),
                available_quantity=Decimal("1000"),
                broker_avg_cost=Decimal("1000.855"),
                currency="TWD",
                as_of_utc=t3,
            ),
        ]

    def inject_execution(self, account_id: str, event: ExecutionEvent) -> None:
        if event.environment != "mock" or event.source != self.source_name:
            raise ValueError("MockBrokerAdapter only accepts mock environment events with source=MOCK_API.")
        self._executions.setdefault(account_id, []).append(event)

    def inject_position_mismatch(
        self, account_id: str, market_code: str, symbol: str, broker_qty: Decimal, broker_cost: Decimal
    ) -> None:
        self._positions.setdefault(account_id, []).append(
            BrokerPositionSnapshot(
                environment="mock",
                account_id=account_id,
                market_code=market_code,
                symbol=symbol,
                source=self.source_name,
                quantity=broker_qty,
                available_quantity=broker_qty,
                broker_avg_cost=broker_cost,
                currency="TWD" if market_code in {"TWSE", "TPEX"} else "USD",
                as_of_utc=_utc_now(),
            )
        )

    def fetch_orders(self, account_id: str) -> list[OrderSnapshot]:
        self._require_connected()
        return list(self._orders.get(account_id, []))

    def fetch_executions(
        self, account_id: str, since_cursor: str | None = None
    ) -> tuple[list[ExecutionEvent], str | None]:
        self._require_connected()
        items = self._executions.get(account_id, [])
        start_idx = int(since_cursor) if since_cursor is not None else 0
        sliced = items[start_idx:]
        next_cursor = str(len(items)) if items else since_cursor
        return list(sliced), next_cursor

    def fetch_positions(self, account_id: str) -> list[BrokerPositionSnapshot]:
        self._require_connected()
        return list(self._positions.get(account_id, []))
