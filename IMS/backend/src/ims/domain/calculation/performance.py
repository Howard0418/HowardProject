"""Pure Domain Performance & Risk Metrics (XIRR, TWR, Max Drawdown, HHI)."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from decimal import Decimal, localcontext

from ims.domain.calculation.core import FORMULA_VERSION
from ims.domain.models.core import ExactResult, ValueStatus

_HUNDRED = Decimal("100")


@dataclass(frozen=True)
class CashFlowPoint:
    flow_date: str
    amount: Decimal  # Negative for outflows (buys), positive for inflows (sells/dividends/ending MV)


@dataclass(frozen=True)
class SubPeriodPoint:
    start_value: Decimal
    end_value: Decimal
    external_cashflow_start: Decimal = Decimal("0")


def calculate_xirr(cashflows: list[CashFlowPoint]) -> ExactResult:
    """Compute annualized XIRR (%) via bisection-guarded Newton solver, returning Decimal."""
    if len(cashflows) < 2:
        return ExactResult.unknown("INSUFFICIENT_CASHFLOWS", FORMULA_VERSION)
    amounts = [cf.amount for cf in cashflows]
    if not (any(a < 0 for a in amounts) and any(a > 0 for a in amounts)):
        return ExactResult.unknown("INSUFFICIENT_CASHFLOWS", FORMULA_VERSION)

    ordered = sorted(cashflows, key=lambda c: c.flow_date)
    d0 = date.fromisoformat(ordered[0].flow_date)
    d_last = date.fromisoformat(ordered[-1].flow_date)
    if (d_last - d0).days == 0:
        return ExactResult.unknown("ZERO_HOLDING_PERIOD", FORMULA_VERSION)

    pts = [((date.fromisoformat(c.flow_date) - d0).days / 365.0, float(c.amount)) for c in ordered]

    def _npv(rate: float) -> float:
        return sum(amt / ((1.0 + rate) ** t) for t, amt in pts)

    # Bracket root in [-0.999999, 100.0] using bisection for guaranteed convergence
    lo, hi = -0.999999, 10.0
    f_lo = _npv(lo)
    f_hi = _npv(hi)
    while f_lo * f_hi > 0 and hi < 1000.0:
        hi *= 2.0
        f_hi = _npv(hi)
    if f_lo * f_hi > 0:
        return ExactResult.unknown("XIRR_NO_CONVERGENCE", FORMULA_VERSION)

    mid = 0.0
    for _ in range(120):
        mid = (lo + hi) / 2.0
        f_mid = _npv(mid)
        if abs(f_mid) < 1e-10 or (hi - lo) < 1e-12:
            break
        if f_lo * f_mid <= 0:
            hi = mid
            f_hi = f_mid
        else:
            lo = mid
            f_lo = f_mid

    with localcontext() as ctx:
        ctx.prec = 28
        pct = Decimal(str(round(mid * 100.0, 6)))
        return ExactResult.actual(pct, FORMULA_VERSION)


def calculate_twr(periods: list[SubPeriodPoint]) -> ExactResult:
    """Compute Time-Weighted Return (%) with exact Decimal arithmetic."""
    if not periods:
        return ExactResult.unknown("NO_SUBPERIODS", FORMULA_VERSION)
    with localcontext() as ctx:
        ctx.prec = 28
        growth = Decimal("1")
        for p in periods:
            denom = p.start_value + p.external_cashflow_start
            if denom <= 0:
                return ExactResult.unknown("NON_POSITIVE_PERIOD_BASE", FORMULA_VERSION)
            growth *= p.end_value / denom
        return ExactResult.actual((growth - Decimal("1")) * _HUNDRED, FORMULA_VERSION)


def calculate_max_drawdown(equity_values: list[Decimal]) -> ExactResult:
    """Compute historical Max Drawdown (%) <= 0 from an ordered equity curve."""
    if len(equity_values) < 2:
        return ExactResult.unknown("INSUFFICIENT_EQUITY_POINTS", FORMULA_VERSION)
    with localcontext() as ctx:
        ctx.prec = 28
        peak = equity_values[0]
        if peak <= 0:
            return ExactResult.unknown("NON_POSITIVE_INITIAL_EQUITY", FORMULA_VERSION)
        max_dd = Decimal("0")
        for val in equity_values[1:]:
            if val > peak:
                peak = val
            dd = ((val - peak) / peak) * _HUNDRED
            if dd < max_dd:
                max_dd = dd
        return ExactResult.actual(max_dd, FORMULA_VERSION)


def calculate_concentration_hhi(market_values: list[Decimal]) -> ExactResult:
    """Compute Herfindahl-Hirschman Index (1/N to 1) across holdings."""
    positive = [v for v in market_values if v > 0]
    if not positive:
        return ExactResult.div_zero("ZERO_TOTAL_MARKET_VALUE", FORMULA_VERSION)
    with localcontext() as ctx:
        ctx.prec = 28
        total = sum(positive, Decimal("0"))
        if total == 0:
            return ExactResult.div_zero("ZERO_TOTAL_MARKET_VALUE", FORMULA_VERSION)
        hhi = sum(((v / total) ** 2 for v in positive), Decimal("0"))
        return ExactResult(value=hhi, status=ValueStatus.ACTUAL, formula_version=FORMULA_VERSION)
