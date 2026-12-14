from decimal import Decimal

import pytest

from ims.domain.calculation import (
    FORMULA_VERSION,
    calculate_average_cost,
    calculate_buy_total_cost,
    calculate_dual_currency_pnl,
    calculate_gross_amount,
    calculate_lot_comparison,
    calculate_market_value,
    calculate_price_change_pct,
    calculate_price_spread,
    calculate_realized_pnl,
    calculate_sell_net_proceeds,
    calculate_unrealized_pnl,
    calculate_unrealized_return_pct,
    estimate_tw_fee,
    estimate_tw_tax,
)
from ims.domain.models.core import ValueStatus


def test_core_formulas_and_fractional_precision() -> None:
    gross = calculate_gross_amount(Decimal("500.00"), Decimal("0.00000001"))
    assert gross.value == Decimal("0.0000050000")
    assert gross.status == ValueStatus.ACTUAL
    assert gross.formula_version == FORMULA_VERSION

    fee_est = estimate_tw_fee(Decimal("1000000"), discount=Decimal("0.6"), min_fee=Decimal("20"))
    assert fee_est.value == Decimal("855")
    assert fee_est.status == ValueStatus.ESTIMATED

    tax_est = estimate_tw_tax(Decimal("1200000"), tax_rate=Decimal("0.003"))
    assert tax_est.value == Decimal("3600")
    assert tax_est.status == ValueStatus.ESTIMATED


def test_golden_vector_2_fractional_us_and_dual_currency_fx_identity() -> None:
    # Buy 0.50000000 VOO @ 500.00 USD, fee 0.00, FX_buy=31.0000; current 520.00 USD, FX_now=32.0000
    cost_usd = calculate_buy_total_cost(Decimal("250.00"), Decimal("0.00"), "ACTUAL")
    mv_usd = calculate_market_value(Decimal("520.00"), Decimal("0.50000000"))
    assert cost_usd.value == Decimal("250.00")
    assert mv_usd.value == Decimal("260.0000000000")

    dual = calculate_dual_currency_pnl(
        cost_orig=cost_usd.value,
        mv_orig=mv_usd.value,
        fx_buy=Decimal("31.0000"),
        fx_now=Decimal("32.0000"),
    )
    assert dual.pnl_original.value == Decimal("10.00")
    assert dual.cost_base.value == Decimal("7750.00")
    assert dual.market_value_base.value == Decimal("8320.00")
    assert dual.asset_pnl_base.value == Decimal("320.00")
    assert dual.fx_pnl_base.value == Decimal("250.00")
    assert dual.total_pnl_base.value == Decimal("570.00")
    assert dual.asset_pnl_base.value + dual.fx_pnl_base.value == dual.total_pnl_base.value


def test_golden_vector_3_unknown_fee_and_divide_by_zero_protection() -> None:
    unk_buy = calculate_buy_total_cost(Decimal("1000000"), None, "UNKNOWN")
    assert unk_buy.value is None
    assert unk_buy.status == ValueStatus.UNKNOWN
    assert unk_buy.reason == "MISSING_BUY_FEE"

    unk_sell = calculate_sell_net_proceeds(Decimal("1200000"), Decimal("1026"), "ACTUAL", None, "UNKNOWN")
    assert unk_sell.value is None
    assert unk_sell.status == ValueStatus.UNKNOWN

    div0_avg = calculate_average_cost(Decimal("0"), Decimal("0"))
    assert div0_avg.value is None
    assert div0_avg.status == ValueStatus.UNDEFINED_DIV_ZERO

    div0_pct = calculate_price_change_pct(Decimal("100"), Decimal("0"))
    assert div0_pct.value is None
    assert div0_pct.status == ValueStatus.UNDEFINED_DIV_ZERO

    mv = calculate_market_value(Decimal("100"), Decimal("10"))
    upnl = calculate_unrealized_pnl(mv, Decimal("0"))
    div0_ret = calculate_unrealized_return_pct(upnl, Decimal("0"))
    assert div0_ret.status == ValueStatus.UNDEFINED_DIV_ZERO

    # Missing FX preserves original USD P&L while marking base currency UNKNOWN
    missing_fx = calculate_dual_currency_pnl(
        cost_orig=Decimal("250"),
        mv_orig=Decimal("260"),
        fx_buy=None,
        fx_now=Decimal("32"),
    )
    assert missing_fx.pnl_original.value == Decimal("10")
    assert missing_fx.fx_pnl_base.status == ValueStatus.UNKNOWN


def test_lot_comparison_returns_all_9_metrics() -> None:
    lot = calculate_lot_comparison(
        acquired_date="2026-01-05",
        as_of_date="2026-03-06",
        original_unit_price=Decimal("1000"),
        cost_per_share=Decimal("1000.855"),
        original_quantity=Decimal("1000"),
        remaining_quantity=Decimal("1000"),
        remaining_cost_basis=Decimal("1000855"),
        current_price=Decimal("1250"),
    )
    assert lot.holding_days == 60
    assert lot.price_spread.value == Decimal("249.145")
    assert lot.unrealized_pnl.value == Decimal("249145")
    assert lot.price_change_pct.value is not None and lot.price_change_pct.value > Decimal("24.89")


def test_float_inputs_rejected() -> None:
    with pytest.raises(TypeError):
        calculate_gross_amount(100.5, Decimal("10"))  # type: ignore[arg-type]
    with pytest.raises(TypeError):
        calculate_price_spread(100.5, Decimal("90"))  # type: ignore[arg-type]
    realized = calculate_realized_pnl(
        calculate_sell_net_proceeds(Decimal("1200000"), Decimal("1026"), "ACTUAL", Decimal("3600"), "ACTUAL"),
        calculate_buy_total_cost(Decimal("1000000"), Decimal("855"), "ACTUAL"),
    )
    assert realized.value == Decimal("194519")
