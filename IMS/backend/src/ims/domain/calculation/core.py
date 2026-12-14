"""Core pure-Decimal financial formulas implementing docs/calculation-rules.md (FORMULA_VERSION v1.0)."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from decimal import ROUND_DOWN, Decimal, localcontext

from ims.domain.models.core import ExactResult, FeeTaxStatus, ValueStatus

FORMULA_VERSION = "v1.0"
_HUNDRED = Decimal("100")


def _ensure_decimal(val: Decimal, name: str) -> Decimal:
    if isinstance(val, bool) or not isinstance(val, Decimal):
        raise TypeError(f"{name} must be Decimal, got {type(val).__name__}")
    if not val.is_finite():
        raise ValueError(f"{name} must be finite Decimal")
    return val


def _combine_status(a: ValueStatus, b: ValueStatus) -> ValueStatus:
    if a == ValueStatus.UNDEFINED_DIV_ZERO or b == ValueStatus.UNDEFINED_DIV_ZERO:
        return ValueStatus.UNDEFINED_DIV_ZERO
    if a == ValueStatus.UNKNOWN or b == ValueStatus.UNKNOWN:
        return ValueStatus.UNKNOWN
    if a == ValueStatus.ESTIMATED or b == ValueStatus.ESTIMATED:
        return ValueStatus.ESTIMATED
    return ValueStatus.ACTUAL


def _fee_status_to_value_status(status: FeeTaxStatus) -> ValueStatus:
    if status == "ACTUAL":
        return ValueStatus.ACTUAL
    if status == "ESTIMATED":
        return ValueStatus.ESTIMATED
    return ValueStatus.UNKNOWN


def calculate_gross_amount(price: Decimal, quantity: Decimal) -> ExactResult:
    p = _ensure_decimal(price, "price")
    q = _ensure_decimal(quantity, "quantity")
    with localcontext() as ctx:
        ctx.prec = 28
        return ExactResult.actual(p * q, FORMULA_VERSION)


def estimate_tw_fee(
    gross_amount: Decimal,
    *,
    fee_rate: Decimal = Decimal("0.001425"),
    discount: Decimal = Decimal("1"),
    min_fee: Decimal = Decimal("20"),
) -> ExactResult:
    """Configurable TW brokerage fee estimator (explicitly marked ESTIMATED)."""
    g = _ensure_decimal(gross_amount, "gross_amount")
    r = _ensure_decimal(fee_rate, "fee_rate")
    d = _ensure_decimal(discount, "discount")
    m = _ensure_decimal(min_fee, "min_fee")
    with localcontext() as ctx:
        ctx.prec = 28
        raw = (g * r * d).quantize(Decimal("1"), rounding=ROUND_DOWN)
        return ExactResult.estimated(max(raw, m), FORMULA_VERSION)


def estimate_tw_tax(gross_amount: Decimal, *, tax_rate: Decimal = Decimal("0.003")) -> ExactResult:
    """Configurable TW securities transaction tax estimator (sell-side only, ESTIMATED)."""
    g = _ensure_decimal(gross_amount, "gross_amount")
    r = _ensure_decimal(tax_rate, "tax_rate")
    with localcontext() as ctx:
        ctx.prec = 28
        tax = (g * r).quantize(Decimal("1"), rounding=ROUND_DOWN)
        return ExactResult.estimated(tax, FORMULA_VERSION)


def calculate_buy_total_cost(
    gross_amount: Decimal,
    fee_amount: Decimal | None,
    fee_status: FeeTaxStatus,
) -> ExactResult:
    g = _ensure_decimal(gross_amount, "gross_amount")
    if fee_amount is None or fee_status == "UNKNOWN":
        return ExactResult.unknown("MISSING_BUY_FEE", FORMULA_VERSION)
    f = _ensure_decimal(fee_amount, "fee_amount")
    with localcontext() as ctx:
        ctx.prec = 28
        status = _fee_status_to_value_status(fee_status)
        return ExactResult(value=g + f, status=status, formula_version=FORMULA_VERSION)


def calculate_sell_net_proceeds(
    gross_amount: Decimal,
    fee_amount: Decimal | None,
    fee_status: FeeTaxStatus,
    tax_amount: Decimal | None,
    tax_status: FeeTaxStatus,
) -> ExactResult:
    g = _ensure_decimal(gross_amount, "gross_amount")
    if fee_amount is None or fee_status == "UNKNOWN":
        return ExactResult.unknown("MISSING_SELL_FEE", FORMULA_VERSION)
    if tax_amount is None or tax_status == "UNKNOWN":
        return ExactResult.unknown("MISSING_SELL_TAX", FORMULA_VERSION)
    f = _ensure_decimal(fee_amount, "fee_amount")
    t = _ensure_decimal(tax_amount, "tax_amount")
    with localcontext() as ctx:
        ctx.prec = 28
        combined = _combine_status(_fee_status_to_value_status(fee_status), _fee_status_to_value_status(tax_status))
        return ExactResult(value=g - f - t, status=combined, formula_version=FORMULA_VERSION)


def calculate_average_cost(
    remaining_total_cost: Decimal | None,
    remaining_quantity: Decimal,
    cost_status: ValueStatus = ValueStatus.ACTUAL,
) -> ExactResult:
    q = _ensure_decimal(remaining_quantity, "remaining_quantity")
    if q == 0:
        return ExactResult.div_zero("ZERO_REMAINING_QUANTITY", FORMULA_VERSION)
    if remaining_total_cost is None or cost_status == ValueStatus.UNKNOWN:
        return ExactResult.unknown("MISSING_TOTAL_COST", FORMULA_VERSION)
    c = _ensure_decimal(remaining_total_cost, "remaining_total_cost")
    with localcontext() as ctx:
        ctx.prec = 28
        return ExactResult(value=c / q, status=cost_status, formula_version=FORMULA_VERSION)


def calculate_price_spread(
    current_price: Decimal | None,
    cost_per_share: Decimal | None,
    cost_status: ValueStatus = ValueStatus.ACTUAL,
) -> ExactResult:
    if current_price is None:
        return ExactResult.unknown("MISSING_CURRENT_PRICE", FORMULA_VERSION)
    if cost_per_share is None or cost_status == ValueStatus.UNKNOWN:
        return ExactResult.unknown("MISSING_COST_PER_SHARE", FORMULA_VERSION)
    p = _ensure_decimal(current_price, "current_price")
    c = _ensure_decimal(cost_per_share, "cost_per_share")
    with localcontext() as ctx:
        ctx.prec = 28
        return ExactResult(value=p - c, status=cost_status, formula_version=FORMULA_VERSION)


def calculate_price_change_pct(
    current_price: Decimal | None,
    cost_per_share: Decimal | None,
    cost_status: ValueStatus = ValueStatus.ACTUAL,
) -> ExactResult:
    if current_price is None:
        return ExactResult.unknown("MISSING_CURRENT_PRICE", FORMULA_VERSION)
    if cost_per_share is None or cost_status == ValueStatus.UNKNOWN:
        return ExactResult.unknown("MISSING_COST_PER_SHARE", FORMULA_VERSION)
    p = _ensure_decimal(current_price, "current_price")
    c = _ensure_decimal(cost_per_share, "cost_per_share")
    if c == 0:
        return ExactResult.div_zero("ZERO_COST_PER_SHARE", FORMULA_VERSION)
    with localcontext() as ctx:
        ctx.prec = 28
        return ExactResult(value=((p - c) / c) * _HUNDRED, status=cost_status, formula_version=FORMULA_VERSION)


def calculate_market_value(current_price: Decimal | None, holding_quantity: Decimal) -> ExactResult:
    q = _ensure_decimal(holding_quantity, "holding_quantity")
    if current_price is None:
        return ExactResult.unknown("MISSING_CURRENT_PRICE", FORMULA_VERSION)
    p = _ensure_decimal(current_price, "current_price")
    with localcontext() as ctx:
        ctx.prec = 28
        return ExactResult.actual(p * q, FORMULA_VERSION)


def calculate_unrealized_pnl(
    market_value: ExactResult,
    remaining_total_cost: Decimal | None,
    cost_status: ValueStatus = ValueStatus.ACTUAL,
) -> ExactResult:
    if market_value.value is None or market_value.status == ValueStatus.UNKNOWN:
        return ExactResult.unknown(market_value.reason or "MISSING_MARKET_VALUE", FORMULA_VERSION)
    if remaining_total_cost is None or cost_status == ValueStatus.UNKNOWN:
        return ExactResult.unknown("MISSING_REMAINING_COST", FORMULA_VERSION)
    c = _ensure_decimal(remaining_total_cost, "remaining_total_cost")
    with localcontext() as ctx:
        ctx.prec = 28
        status = _combine_status(market_value.status, cost_status)
        return ExactResult(value=market_value.value - c, status=status, formula_version=FORMULA_VERSION)


def calculate_unrealized_return_pct(
    unrealized_pnl: ExactResult,
    remaining_total_cost: Decimal | None,
    cost_status: ValueStatus = ValueStatus.ACTUAL,
) -> ExactResult:
    if unrealized_pnl.value is None or unrealized_pnl.status == ValueStatus.UNKNOWN:
        return ExactResult.unknown(unrealized_pnl.reason or "MISSING_UNREALIZED_PNL", FORMULA_VERSION)
    if remaining_total_cost is None or cost_status == ValueStatus.UNKNOWN:
        return ExactResult.unknown("MISSING_REMAINING_COST", FORMULA_VERSION)
    c = _ensure_decimal(remaining_total_cost, "remaining_total_cost")
    if c == 0:
        return ExactResult.div_zero("ZERO_REMAINING_COST", FORMULA_VERSION)
    with localcontext() as ctx:
        ctx.prec = 28
        status = _combine_status(unrealized_pnl.status, cost_status)
        return ExactResult(value=(unrealized_pnl.value / c) * _HUNDRED, status=status, formula_version=FORMULA_VERSION)


def calculate_realized_pnl(sell_net_proceeds: ExactResult, disposed_cost_basis: ExactResult) -> ExactResult:
    if sell_net_proceeds.value is None or sell_net_proceeds.status == ValueStatus.UNKNOWN:
        return ExactResult.unknown(sell_net_proceeds.reason or "MISSING_SELL_PROCEEDS", FORMULA_VERSION)
    if disposed_cost_basis.value is None or disposed_cost_basis.status == ValueStatus.UNKNOWN:
        return ExactResult.unknown(disposed_cost_basis.reason or "MISSING_DISPOSED_COST", FORMULA_VERSION)
    with localcontext() as ctx:
        ctx.prec = 28
        status = _combine_status(sell_net_proceeds.status, disposed_cost_basis.status)
        return ExactResult(
            value=sell_net_proceeds.value - disposed_cost_basis.value,
            status=status,
            formula_version=FORMULA_VERSION,
        )


@dataclass(frozen=True)
class DualCurrencyPnlResult:
    pnl_original: ExactResult
    cost_base: ExactResult
    market_value_base: ExactResult
    asset_pnl_base: ExactResult
    fx_pnl_base: ExactResult
    total_pnl_base: ExactResult


def calculate_dual_currency_pnl(
    *,
    cost_orig: Decimal | None,
    mv_orig: Decimal | None,
    fx_buy: Decimal | None,
    fx_now: Decimal | None,
    cost_status: ValueStatus = ValueStatus.ACTUAL,
) -> DualCurrencyPnlResult:
    """Decompose total base-currency P&L into Asset P&L + FX P&L with exact additive identity."""
    if cost_orig is None or mv_orig is None or cost_status == ValueStatus.UNKNOWN:
        unk = ExactResult.unknown("MISSING_ORIG_COST_OR_MV", FORMULA_VERSION)
        return DualCurrencyPnlResult(unk, unk, unk, unk, unk, unk)

    c = _ensure_decimal(cost_orig, "cost_orig")
    mv = _ensure_decimal(mv_orig, "mv_orig")
    with localcontext() as ctx:
        ctx.prec = 28
        pnl_orig = ExactResult(value=mv - c, status=cost_status, formula_version=FORMULA_VERSION)
        if fx_buy is None or fx_now is None:
            unk_fx = ExactResult.unknown("MISSING_FX_RATE", FORMULA_VERSION)
            return DualCurrencyPnlResult(pnl_orig, unk_fx, unk_fx, unk_fx, unk_fx, unk_fx)
        fb = _ensure_decimal(fx_buy, "fx_buy")
        fn = _ensure_decimal(fx_now, "fx_now")
        cost_base = ExactResult(value=c * fb, status=cost_status, formula_version=FORMULA_VERSION)
        mv_base = ExactResult.actual(mv * fn, FORMULA_VERSION)
        asset_pnl_base = ExactResult(value=(mv - c) * fn, status=cost_status, formula_version=FORMULA_VERSION)
        fx_pnl_base = ExactResult(value=c * (fn - fb), status=cost_status, formula_version=FORMULA_VERSION)
        total_pnl_base = ExactResult(value=mv * fn - c * fb, status=cost_status, formula_version=FORMULA_VERSION)
        return DualCurrencyPnlResult(
            pnl_original=pnl_orig,
            cost_base=cost_base,
            market_value_base=mv_base,
            asset_pnl_base=asset_pnl_base,
            fx_pnl_base=fx_pnl_base,
            total_pnl_base=total_pnl_base,
        )


@dataclass(frozen=True)
class LotComparisonResult:
    acquired_date: str
    buy_price: Decimal | None
    buy_quantity: Decimal
    remaining_quantity: Decimal
    current_price: Decimal | None
    price_spread: ExactResult
    price_change_pct: ExactResult
    unrealized_pnl: ExactResult
    holding_days: int


def calculate_lot_comparison(
    *,
    acquired_date: str,
    as_of_date: str,
    original_unit_price: Decimal | None,
    cost_per_share: Decimal | None,
    original_quantity: Decimal,
    remaining_quantity: Decimal,
    remaining_cost_basis: Decimal | None,
    current_price: Decimal | None,
    cost_status: ValueStatus = ValueStatus.ACTUAL,
) -> LotComparisonResult:
    """Compute all 9 historical buy-lot comparison metrics required by FR-006."""
    d_buy = date.fromisoformat(acquired_date)
    d_now = date.fromisoformat(as_of_date)
    holding_days = max((d_now - d_buy).days, 0)
    spread = calculate_price_spread(current_price, cost_per_share, cost_status)
    pct = calculate_price_change_pct(current_price, cost_per_share, cost_status)
    mv = calculate_market_value(current_price, remaining_quantity)
    upnl = calculate_unrealized_pnl(mv, remaining_cost_basis, cost_status)
    return LotComparisonResult(
        acquired_date=acquired_date,
        buy_price=original_unit_price,
        buy_quantity=original_quantity,
        remaining_quantity=remaining_quantity,
        current_price=current_price,
        price_spread=spread,
        price_change_pct=pct,
        unrealized_pnl=upnl,
        holding_days=holding_days,
    )
