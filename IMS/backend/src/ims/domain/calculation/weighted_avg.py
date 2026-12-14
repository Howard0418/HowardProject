"""Moving Weighted Average Cost Engine (strictly separated from FIFO)."""

from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal, localcontext

from ims.domain.calculation.core import (
    FORMULA_VERSION,
    calculate_average_cost,
    calculate_market_value,
    calculate_unrealized_pnl,
    calculate_unrealized_return_pct,
)
from ims.domain.calculation.fifo import (
    CostLedgerEntry,
    OversellError,
    _entry_buy_cost,
    _entry_sell_proceeds,
    _merge_status,
)
from ims.domain.models.core import ExactResult, ValueStatus


@dataclass(frozen=True)
class WeightedAvgStepRecord:
    tx_id: str
    effective_at_utc: str
    qty_after: Decimal
    total_cost_after: ExactResult
    avg_unit_cost_after: ExactResult
    disposed_cost_basis: ExactResult | None
    realized_pnl: ExactResult | None


@dataclass(frozen=True)
class WeightedAvgCalculationResult:
    holding_quantity: Decimal
    remaining_cost: ExactResult
    avg_cost: ExactResult
    realized_pnl_cum: ExactResult
    market_value: ExactResult
    unrealized_pnl: ExactResult
    unrealized_return_pct: ExactResult
    steps: list[WeightedAvgStepRecord] = field(default_factory=list)
    formula_version: str = FORMULA_VERSION


def calculate_weighted_average(
    entries: list[CostLedgerEntry],
    *,
    current_price: Decimal | None = None,
) -> WeightedAvgCalculationResult:
    """Replay transactions strictly using Moving Weighted Average Cost."""
    qty = Decimal("0")
    total_cost: Decimal | None = Decimal("0")
    cost_status = ValueStatus.ACTUAL
    cost_unknown_reason: str | None = None

    realized_sum = Decimal("0")
    realized_status = ValueStatus.ACTUAL
    realized_unknown_reason: str | None = None

    steps: list[WeightedAvgStepRecord] = []

    with localcontext() as ctx:
        ctx.prec = 28
        for entry in entries:
            disposed_res: ExactResult | None = None
            realized_res: ExactResult | None = None

            if entry.tx_type in {"BUY", "DCA_BUY", "DRIP", "TRANSFER_IN"}:
                buy_cost = _entry_buy_cost(entry)
                qty = qty + entry.quantity
                if buy_cost.value is None or buy_cost.status == ValueStatus.UNKNOWN:
                    total_cost = None
                    cost_status = ValueStatus.UNKNOWN
                    cost_unknown_reason = cost_unknown_reason or buy_cost.reason or "MISSING_BUY_COST"
                elif total_cost is not None and cost_status != ValueStatus.UNKNOWN:
                    total_cost = total_cost + buy_cost.value
                    cost_status = _merge_status(cost_status, buy_cost.status)

            elif entry.tx_type == "SPLIT_ADJUST":
                if entry.split_ratio_numerator is None or entry.split_ratio_denominator is None:
                    raise ValueError("SPLIT_ADJUST requires ratio numerator and denominator")
                factor = entry.split_ratio_numerator / entry.split_ratio_denominator
                qty = qty * factor
                # Total cost is strictly conserved across stock splits.

            elif entry.tx_type in {"SELL", "TRANSFER_OUT"}:
                if entry.quantity > qty:
                    raise OversellError(f"WAC oversell on tx={entry.tx_id}: sell={entry.quantity} > holding={qty}")
                proceeds_res = _entry_sell_proceeds(entry)

                if total_cost is None or cost_status == ValueStatus.UNKNOWN:
                    disposed_res = ExactResult.unknown(cost_unknown_reason or "MISSING_AVG_COST", FORMULA_VERSION)
                else:
                    if entry.quantity == qty:
                        disposed_val = total_cost
                        total_cost = Decimal("0")
                    else:
                        avg_before = total_cost / qty
                        disposed_val = avg_before * entry.quantity
                        total_cost = total_cost - disposed_val
                    disposed_res = ExactResult(value=disposed_val, status=cost_status, formula_version=FORMULA_VERSION)

                qty = qty - entry.quantity
                if qty == 0 and total_cost == Decimal("0"):
                    # Clean slate after full exit
                    cost_status = ValueStatus.ACTUAL
                    cost_unknown_reason = None

                if proceeds_res.value is None or disposed_res.value is None:
                    reason = proceeds_res.reason or disposed_res.reason or "MISSING_REALIZED_INPUT"
                    realized_res = ExactResult.unknown(reason, FORMULA_VERSION)
                    realized_status = ValueStatus.UNKNOWN
                    realized_unknown_reason = realized_unknown_reason or reason
                else:
                    st = _merge_status(proceeds_res.status, disposed_res.status)
                    pnl_val = proceeds_res.value - disposed_res.value
                    realized_res = ExactResult(value=pnl_val, status=st, formula_version=FORMULA_VERSION)
                    if realized_status != ValueStatus.UNKNOWN:
                        realized_sum += pnl_val
                        realized_status = _merge_status(realized_status, st)

            cost_after = (
                ExactResult.unknown(cost_unknown_reason or "MISSING_TOTAL_COST", FORMULA_VERSION)
                if (total_cost is None or cost_status == ValueStatus.UNKNOWN)
                else ExactResult(value=total_cost, status=cost_status, formula_version=FORMULA_VERSION)
            )
            avg_after = calculate_average_cost(cost_after.value, qty, cost_after.status)
            steps.append(
                WeightedAvgStepRecord(
                    tx_id=entry.tx_id,
                    effective_at_utc=entry.effective_at_utc,
                    qty_after=qty,
                    total_cost_after=cost_after,
                    avg_unit_cost_after=avg_after,
                    disposed_cost_basis=disposed_res,
                    realized_pnl=realized_res,
                )
            )

        rem_cost = (
            ExactResult.unknown(cost_unknown_reason or "MISSING_TOTAL_COST", FORMULA_VERSION)
            if (total_cost is None or cost_status == ValueStatus.UNKNOWN)
            else ExactResult(value=total_cost, status=cost_status, formula_version=FORMULA_VERSION)
        )
        avg_cost = calculate_average_cost(rem_cost.value, qty, rem_cost.status)
        mv = calculate_market_value(current_price, qty)
        upnl = calculate_unrealized_pnl(mv, rem_cost.value, rem_cost.status)
        uret = calculate_unrealized_return_pct(upnl, rem_cost.value, rem_cost.status)
        realized_cum = (
            ExactResult.unknown(realized_unknown_reason or "MISSING_REALIZED_INPUT", FORMULA_VERSION)
            if realized_status == ValueStatus.UNKNOWN
            else ExactResult(value=realized_sum, status=realized_status, formula_version=FORMULA_VERSION)
        )

        return WeightedAvgCalculationResult(
            holding_quantity=qty,
            remaining_cost=rem_cost,
            avg_cost=avg_cost,
            realized_pnl_cum=realized_cum,
            market_value=mv,
            unrealized_pnl=upnl,
            unrealized_return_pct=uret,
            steps=steps,
            formula_version=FORMULA_VERSION,
        )
