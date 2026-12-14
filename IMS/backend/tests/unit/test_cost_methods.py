from decimal import Decimal

import pytest

from ims.domain.calculation import (
    CostLedgerEntry,
    OversellError,
    calculate_fifo,
    calculate_weighted_average,
)
from ims.domain.models.core import ValueStatus


def test_golden_vector_1_tw2330_wac_vs_fifo_strict_separation() -> None:
    entries = [
        CostLedgerEntry(
            tx_id="tx-1",
            tx_type="BUY",
            trade_date="2026-01-05",
            effective_at_utc="2026-01-05T01:00:00Z",
            quantity=Decimal("1000"),
            unit_price=Decimal("1000"),
            fee_amount=Decimal("855"),
            fee_status="ACTUAL",
            tax_amount=Decimal("0"),
            tax_status="ACTUAL",
        ),
        CostLedgerEntry(
            tx_id="tx-2",
            tx_type="BUY",
            trade_date="2026-02-05",
            effective_at_utc="2026-02-05T01:00:00Z",
            quantity=Decimal("1000"),
            unit_price=Decimal("1100"),
            fee_amount=Decimal("940"),
            fee_status="ACTUAL",
            tax_amount=Decimal("0"),
            tax_status="ACTUAL",
        ),
        CostLedgerEntry(
            tx_id="tx-3",
            tx_type="SELL",
            trade_date="2026-03-05",
            effective_at_utc="2026-03-05T01:00:00Z",
            quantity=Decimal("1000"),
            unit_price=Decimal("1200"),
            fee_amount=Decimal("1026"),
            fee_status="ACTUAL",
            tax_amount=Decimal("3600"),
            tax_status="ACTUAL",
        ),
    ]
    current_price = Decimal("1250")

    wac = calculate_weighted_average(entries, current_price=current_price)
    fifo = calculate_fifo(entries, current_price=current_price)

    # Weighted Average exact check
    assert wac.holding_quantity == Decimal("1000")
    assert wac.remaining_cost.value == Decimal("1050897.5")
    assert wac.avg_cost.value == Decimal("1050.8975")
    assert wac.realized_pnl_cum.value == Decimal("144476.5")
    assert wac.market_value.value == Decimal("1250000")
    assert wac.unrealized_pnl.value == Decimal("199102.5")

    # FIFO exact check
    assert fifo.holding_quantity == Decimal("1000")
    assert fifo.remaining_cost.value == Decimal("1100940")
    assert fifo.avg_cost.value == Decimal("1100.94")
    assert fifo.realized_pnl_cum.value == Decimal("194519")
    assert fifo.market_value.value == Decimal("1250000")
    assert fifo.unrealized_pnl.value == Decimal("149060")
    assert fifo.lots[0].is_closed is True and fifo.lots[0].remaining_quantity == Decimal("0")
    assert fifo.lots[1].is_closed is False and fifo.lots[1].remaining_quantity == Decimal("1000")

    # Cumulative total P&L conservation law
    assert wac.realized_pnl_cum.value + wac.unrealized_pnl.value == Decimal("343579")
    assert fifo.realized_pnl_cum.value + fifo.unrealized_pnl.value == Decimal("343579")


def test_stock_split_conserves_total_cost_in_both_methods() -> None:
    entries = [
        CostLedgerEntry(
            tx_id="b1",
            tx_type="BUY",
            trade_date="2026-01-01",
            effective_at_utc="2026-01-01T14:30:00Z",
            quantity=Decimal("10"),
            unit_price=Decimal("200"),
            fee_amount=Decimal("0"),
            fee_status="ACTUAL",
            tax_amount=Decimal("0"),
            tax_status="ACTUAL",
        ),
        CostLedgerEntry(
            tx_id="sp1",
            tx_type="SPLIT_ADJUST",
            trade_date="2026-06-01",
            effective_at_utc="2026-06-01T00:00:00Z",
            quantity=Decimal("0"),
            split_ratio_numerator=Decimal("2"),
            split_ratio_denominator=Decimal("1"),
        ),
    ]
    wac = calculate_weighted_average(entries, current_price=Decimal("110"))
    fifo = calculate_fifo(entries, current_price=Decimal("110"))

    assert wac.holding_quantity == Decimal("20")
    assert wac.remaining_cost.value == Decimal("2000")
    assert wac.avg_cost.value == Decimal("100")

    assert fifo.holding_quantity == Decimal("20")
    assert fifo.remaining_cost.value == Decimal("2000")
    assert fifo.lots[0].adjusted_quantity == Decimal("20")
    assert fifo.lots[0].cost_per_share == Decimal("100")


def test_multi_lot_partial_sell_proceeds_exact_sum_and_oversell_guard() -> None:
    entries = [
        CostLedgerEntry("b1", "BUY", "2026-01-01", "2026-01-01T01:00:00Z", Decimal("10"), Decimal("100"), Decimal("0"), "ACTUAL", Decimal("0"), "ACTUAL"),
        CostLedgerEntry("b2", "BUY", "2026-01-02", "2026-01-02T01:00:00Z", Decimal("10"), Decimal("120"), Decimal("0"), "ACTUAL", Decimal("0"), "ACTUAL"),
        CostLedgerEntry("s1", "SELL", "2026-01-03", "2026-01-03T01:00:00Z", Decimal("15"), Decimal("130"), Decimal("10"), "ACTUAL", Decimal("5"), "ACTUAL"),
    ]
    fifo = calculate_fifo(entries, current_price=Decimal("130"))
    assert len(fifo.allocations) == 2
    total_alloc_proceeds = sum((a.proceeds_net.value for a in fifo.allocations if a.proceeds_net.value is not None), Decimal("0"))
    assert total_alloc_proceeds == Decimal("1935")  # 15*130 - 10 - 5

    oversell = entries + [
        CostLedgerEntry("s2", "SELL", "2026-01-04", "2026-01-04T01:00:00Z", Decimal("6"), Decimal("130"), Decimal("0"), "ACTUAL", Decimal("0"), "ACTUAL")
    ]
    with pytest.raises(OversellError):
        calculate_fifo(oversell)
    with pytest.raises(OversellError):
        calculate_weighted_average(oversell)


def test_unknown_fee_propagates_without_defaulting_to_zero() -> None:
    entries = [
        CostLedgerEntry("b1", "BUY", "2026-01-01", "2026-01-01T01:00:00Z", Decimal("100"), Decimal("50"), None, "UNKNOWN", Decimal("0"), "ACTUAL"),
    ]
    wac = calculate_weighted_average(entries, current_price=Decimal("60"))
    fifo = calculate_fifo(entries, current_price=Decimal("60"))
    assert wac.remaining_cost.status == ValueStatus.UNKNOWN and wac.remaining_cost.value is None
    assert wac.unrealized_pnl.status == ValueStatus.UNKNOWN and wac.unrealized_pnl.value is None
    assert fifo.remaining_cost.status == ValueStatus.UNKNOWN and fifo.remaining_cost.value is None
    assert fifo.unrealized_pnl.status == ValueStatus.UNKNOWN and fifo.unrealized_pnl.value is None
