from decimal import Decimal

import pytest

from ims.adapters.brokers import MockBrokerAdapter
from ims.domain.models.core import ExecutionEvent


def test_mock_broker_scenarios_and_cursor_backfill() -> None:
    broker = MockBrokerAdapter()
    broker.seed_synthetic_scenario("acct-mock")

    # Disconnected raises ConnectionError
    with pytest.raises(ConnectionError):
        broker.fetch_executions("acct-mock")

    assert broker.connect() is True
    assert broker.health_check()["read_only_verified"] == "CONFIRMED"

    orders = broker.fetch_orders("acct-mock")
    assert len(orders) == 3
    assert all(o.environment == "mock" and o.source == "MOCK_API" for o in orders)

    # Fetch initial batch
    batch1, cursor1 = broker.fetch_executions("acct-mock")
    assert len(batch1) == 3
    assert cursor1 == "3"
    assert batch1[2].fee_amount is None and batch1[2].fee_status == "UNKNOWN"

    # Simulate disconnect, offline execution arrives, then reconnect and backfill from cursor
    broker.simulate_disconnect("LINK_LOST")
    assert broker.health_check()["connected"] is False

    offline_fill = ExecutionEvent(
        environment="mock",
        account_id="acct-mock",
        market_code="TWSE",
        symbol="0050",
        source="MOCK_API",
        external_execution_id="MEXEC-004",
        external_order_id="MORD-002",
        side="BUY",
        price=Decimal("185"),
        quantity=Decimal("300"),
        gross_amount=Decimal("55500"),
        fee_amount=Decimal("50"),
        fee_status="ACTUAL",
        tax_amount=Decimal("0"),
        tax_status="ACTUAL",
        currency="TWD",
        trade_date="2026-12-03",
        executed_at_utc="2026-12-03T01:20:00.000000Z",
        received_at_utc="2026-12-03T01:20:01.000000Z",
    )
    broker.inject_execution("acct-mock", offline_fill)

    broker.connect()
    batch2, cursor2 = broker.fetch_executions("acct-mock", since_cursor=cursor1)
    assert len(batch2) == 1
    assert batch2[0].external_execution_id == "MEXEC-004"
    assert cursor2 == "4"
