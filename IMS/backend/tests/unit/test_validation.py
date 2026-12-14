from decimal import Decimal

import pytest

from ims.domain.ports.adapters import BrokerAdapterPort
from ims.domain.validation import (
    validate_corporate_action,
    validate_execution,
    validate_order,
    validate_quote,
)


def test_broker_adapter_port_is_strictly_read_only() -> None:
    forbidden = ("place", "submit", "create_order", "modify", "amend", "cancel", "trade", "buy", "sell")
    members = [m.lower() for m in dir(BrokerAdapterPort) if not m.startswith("_")]
    for member in members:
        assert not any(word in member for word in forbidden), f"Forbidden trading method found: {member}"


def test_validate_execution_preserves_unknown_fees_and_rejects_floats() -> None:
    now = "2026-12-03T07:20:00.000000Z"
    res = validate_execution(
        {
            "environment": "mock",
            "account_id": "acct-1",
            "market_code": "TWSE",
            "symbol": "2330",
            "source": "MOCK_API",
            "external_execution_id": "EX-1",
            "side": "BUY",
            "price": "1000.50",
            "quantity": "100",
            "fee_amount": None,
            "tax_amount": "0",
            "tax_status": "ACTUAL",
            "currency": "TWD",
            "trade_date": "2026-12-03",
            "executed_at_utc": now,
            "received_at_utc": now,
        }
    )
    assert res.ok is True and res.data is not None
    assert res.data.gross_amount == Decimal("100050.00")
    assert res.data.fee_amount is None
    assert res.data.fee_status == "UNKNOWN"
    assert res.data.tax_amount == Decimal("0")
    assert res.data.tax_status == "ACTUAL"

    # Float must be rejected
    bad_float = validate_execution(
        {
            "environment": "mock",
            "account_id": "acct-1",
            "market_code": "TWSE",
            "symbol": "2330",
            "source": "MOCK_API",
            "external_execution_id": "EX-2",
            "side": "BUY",
            "price": 1000.5,
            "quantity": "100",
            "currency": "TWD",
            "trade_date": "2026-12-03",
            "executed_at_utc": now,
            "received_at_utc": now,
        }
    )
    assert bad_float.ok is False
    assert any(i.code == "FLOAT_FORBIDDEN" for i in bad_float.issues)


def test_validate_order_maps_unknown_status_to_unconfirmed() -> None:
    now = "2026-12-03T07:20:00.000000Z"
    res = validate_order(
        {
            "environment": "mock",
            "account_id": "acct-1",
            "market_code": "TWSE",
            "symbol": "0050",
            "source": "MOCK_API",
            "external_order_id": "ORD-1",
            "side": "BUY",
            "order_price": "180.5",
            "order_quantity": "1000",
            "currency": "TWD",
            "status": "MYSTERY_BROKER_CODE",
            "trade_date": "2026-12-03",
            "ordered_at_utc": now,
            "received_at_utc": now,
        }
    )
    assert res.ok is True and res.data is not None
    assert res.data.status == "UNCONFIRMED"


def test_validate_quote_blocks_mock_mislabeled_as_realtime() -> None:
    now = "2026-12-03T07:20:00.000000Z"
    bad = validate_quote(
        {
            "environment": "mock",
            "market_code": "NASDAQ",
            "symbol": "AAPL",
            "source": "MOCK_QUOTE",
            "exchange_scope": "MOCK",
            "currency": "USD",
            "last_price": "225.12",
            "freshness_status": "REALTIME",
            "market_session": "REGULAR",
            "received_at_utc": now,
        }
    )
    assert bad.ok is False
    assert any(i.code == "MOCK_MISLABELED" for i in bad.issues)


@pytest.mark.parametrize("num,den,expected_ok", [("2", "1", True), ("0", "1", False), ("-1", "1", False)])
def test_validate_corporate_action_ratio(num: str, den: str, expected_ok: bool) -> None:
    res = validate_corporate_action(
        {
            "environment": "mock",
            "market_code": "NASDAQ",
            "symbol": "NVDA",
            "action_type": "SPLIT",
            "effective_date": "2026-06-10",
            "ratio_numerator": num,
            "ratio_denominator": den,
            "source": "MANUAL",
        }
    )
    assert res.ok is expected_ok
