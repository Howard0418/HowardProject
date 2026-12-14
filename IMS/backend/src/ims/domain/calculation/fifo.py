"""FIFO Lot-based Cost Engine (strictly separated from Weighted Average)."""

from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal, localcontext
from typing import Literal

from ims.domain.calculation.core import (
    FORMULA_VERSION,
    calculate_average_cost,
    calculate_buy_total_cost,
    calculate_gross_amount,
    calculate_market_value,
    calculate_sell_net_proceeds,
    calculate_unrealized_pnl,
    calculate_unrealized_return_pct,
)
from ims.domain.models.core import ExactResult, FeeTaxStatus, ValueStatus

LedgerTxType = Literal["BUY", "DCA_BUY", "DRIP", "TRANSFER_IN", "SELL", "TRANSFER_OUT", "SPLIT_ADJUST"]


class OversellError(ValueError):
    """Raised when sell quantity exceeds available holding quantity."""


@dataclass(frozen=True)
class CostLedgerEntry:
    tx_id: str
    tx_type: LedgerTxType
    trade_date: str
    effective_at_utc: str
    quantity: Decimal
    unit_price: Decimal | None = None
    fee_amount: Decimal | None = None
    fee_status: FeeTaxStatus = "UNKNOWN"
    tax_amount: Decimal | None = None
    tax_status: FeeTaxStatus = "UNKNOWN"
    explicit_total_cost: Decimal | None = None
    explicit_cost_status: FeeTaxStatus | None = None
    split_ratio_numerator: Decimal | None = None
    split_ratio_denominator: Decimal | None = None


@dataclass
class TaxLotState:
    lot_id: str
    open_tx_id: str
    acquired_date: str
    acquired_at_utc: str
    original_quantity: Decimal
    adjusted_quantity: Decimal
    remaining_quantity: Decimal
    original_unit_price: Decimal | None
    total_cost_basis: Decimal | None
    remaining_cost_basis: Decimal | None
    cost_per_share: Decimal | None
    cost_status: ValueStatus
    is_closed: bool = False


@dataclass(frozen=True)
class FifoAllocationRecord:
    sell_tx_id: str
    lot_id: str
    allocated_quantity: Decimal
    allocated_cost_basis: ExactResult
    proceeds_net: ExactResult
    realized_pnl: ExactResult


@dataclass(frozen=True)
class FifoCalculationResult:
    holding_quantity: Decimal
    remaining_cost: ExactResult
    avg_cost: ExactResult
    realized_pnl_cum: ExactResult
    market_value: ExactResult
    unrealized_pnl: ExactResult
    unrealized_return_pct: ExactResult
    lots: list[TaxLotState] = field(default_factory=list)
    allocations: list[FifoAllocationRecord] = field(default_factory=list)
    formula_version: str = FORMULA_VERSION


def _entry_buy_cost(entry: CostLedgerEntry) -> ExactResult:
    if entry.explicit_total_cost is not None:
        st = ValueStatus(entry.explicit_cost_status or "ACTUAL")
        return ExactResult(value=entry.explicit_total_cost, status=st, formula_version=FORMULA_VERSION)
    if entry.unit_price is None:
        return ExactResult.unknown("MISSING_UNIT_PRICE", FORMULA_VERSION)
    gross = calculate_gross_amount(entry.unit_price, entry.quantity)
    assert gross.value is not None
    return calculate_buy_total_cost(gross.value, entry.fee_amount, entry.fee_status)


def _entry_sell_proceeds(entry: CostLedgerEntry) -> ExactResult:
    if entry.unit_price is None:
        return ExactResult.unknown("MISSING_SELL_PRICE", FORMULA_VERSION)
    gross = calculate_gross_amount(entry.unit_price, entry.quantity)
    assert gross.value is not None
    return calculate_sell_net_proceeds(
        gross.value,
        entry.fee_amount,
        entry.fee_status,
        entry.tax_amount,
        entry.tax_status,
    )


def _merge_status(a: ValueStatus, b: ValueStatus) -> ValueStatus:
    if a == ValueStatus.UNKNOWN or b == ValueStatus.UNKNOWN:
        return ValueStatus.UNKNOWN
    if a == ValueStatus.ESTIMATED or b == ValueStatus.ESTIMATED:
        return ValueStatus.ESTIMATED
    return ValueStatus.ACTUAL


def calculate_fifo(
    entries: list[CostLedgerEntry],
    *,
    current_price: Decimal | None = None,
) -> FifoCalculationResult:
    """Replay transactions strictly using FIFO lot matching."""
    lots: list[TaxLotState] = []
    allocations: list[FifoAllocationRecord] = []
    realized_sum = Decimal("0")
    realized_status = ValueStatus.ACTUAL
    realized_unknown_reason: str | None = None

    with localcontext() as ctx:
        ctx.prec = 28
        for idx, entry in enumerate(entries, start=1):
            if entry.tx_type in {"BUY", "DCA_BUY", "DRIP", "TRANSFER_IN"}:
                cost_res = _entry_buy_cost(entry)
                cps = (cost_res.value / entry.quantity) if (cost_res.value is not None and entry.quantity > 0) else None
                lots.append(
                    TaxLotState(
                        lot_id=f"LOT-{idx}-{entry.tx_id}",
                        open_tx_id=entry.tx_id,
                        acquired_date=entry.trade_date,
                        acquired_at_utc=entry.effective_at_utc,
                        original_quantity=entry.quantity,
                        adjusted_quantity=entry.quantity,
                        remaining_quantity=entry.quantity,
                        original_unit_price=entry.unit_price,
                        total_cost_basis=cost_res.value,
                        remaining_cost_basis=cost_res.value,
                        cost_per_share=cps,
                        cost_status=cost_res.status,
                        is_closed=False,
                    )
                )
            elif entry.tx_type == "SPLIT_ADJUST":
                if entry.split_ratio_numerator is None or entry.split_ratio_denominator is None:
                    raise ValueError("SPLIT_ADJUST requires ratio numerator and denominator")
                factor = entry.split_ratio_numerator / entry.split_ratio_denominator
                for lot in lots:
                    if not lot.is_closed and lot.remaining_quantity > 0:
                        lot.adjusted_quantity = lot.adjusted_quantity * factor
                        lot.remaining_quantity = lot.remaining_quantity * factor
                        if lot.remaining_cost_basis is not None and lot.remaining_quantity > 0:
                            lot.cost_per_share = lot.remaining_cost_basis / lot.remaining_quantity
            elif entry.tx_type in {"SELL", "TRANSFER_OUT"}:
                total_open = sum((l.remaining_quantity for l in lots if not l.is_closed), Decimal("0"))
                if entry.quantity > total_open:
                    raise OversellError(f"FIFO oversell on tx={entry.tx_id}: sell={entry.quantity} > open={total_open}")
                proceeds_res = _entry_sell_proceeds(entry)
                need = entry.quantity
                allocated_proceeds_so_far = Decimal("0")

                for lot in lots:
                    if need == 0:
                        break
                    if lot.is_closed or lot.remaining_quantity == 0:
                        continue
                    take = min(lot.remaining_quantity, need)
                    is_last_chunk = take == need

                    if lot.remaining_cost_basis is None or lot.cost_status == ValueStatus.UNKNOWN:
                        alloc_cost_res = ExactResult.unknown("MISSING_LOT_COST", FORMULA_VERSION)
                    else:
                        if take == lot.remaining_quantity:
                            alloc_cost = lot.remaining_cost_basis
                            lot.remaining_cost_basis = Decimal("0")
                        else:
                            alloc_cost = lot.remaining_cost_basis * (take / lot.remaining_quantity)
                            lot.remaining_cost_basis = lot.remaining_cost_basis - alloc_cost
                        alloc_cost_res = ExactResult(value=alloc_cost, status=lot.cost_status, formula_version=FORMULA_VERSION)

                    lot.remaining_quantity = lot.remaining_quantity - take
                    if lot.remaining_quantity == 0:
                        lot.is_closed = True

                    if proceeds_res.value is None or proceeds_res.status == ValueStatus.UNKNOWN:
                        part_proc_res = ExactResult.unknown(proceeds_res.reason or "MISSING_SELL_PROCEEDS", FORMULA_VERSION)
                    else:
                        if is_last_chunk:
                            part_proc = proceeds_res.value - allocated_proceeds_so_far
                        else:
                            part_proc = proceeds_res.value * (take / entry.quantity)
                            allocated_proceeds_so_far += part_proc
                        part_proc_res = ExactResult(value=part_proc, status=proceeds_res.status, formula_version=FORMULA_VERSION)

                    if part_proc_res.value is None or alloc_cost_res.value is None:
                        reason = part_proc_res.reason or alloc_cost_res.reason or "MISSING_PNL_INPUT"
                        part_pnl = ExactResult.unknown(reason, FORMULA_VERSION)
                        realized_status = ValueStatus.UNKNOWN
                        realized_unknown_reason = realized_unknown_reason or reason
                    else:
                        st = _merge_status(part_proc_res.status, alloc_cost_res.status)
                        pnl_val = part_proc_res.value - alloc_cost_res.value
                        part_pnl = ExactResult(value=pnl_val, status=st, formula_version=FORMULA_VERSION)
                        if realized_status != ValueStatus.UNKNOWN:
                            realized_sum += pnl_val
                            realized_status = _merge_status(realized_status, st)

                    allocations.append(
                        FifoAllocationRecord(
                            sell_tx_id=entry.tx_id,
                            lot_id=lot.lot_id,
                            allocated_quantity=take,
                            allocated_cost_basis=alloc_cost_res,
                            proceeds_net=part_proc_res,
                            realized_pnl=part_pnl,
                        )
                    )
                    need -= take

        open_lots = [l for l in lots if not l.is_closed and l.remaining_quantity > 0]
        holding_qty = sum((l.remaining_quantity for l in open_lots), Decimal("0"))

        if not open_lots:
            rem_cost = ExactResult.actual(Decimal("0"), FORMULA_VERSION)
        elif any(l.remaining_cost_basis is None or l.cost_status == ValueStatus.UNKNOWN for l in open_lots):
            rem_cost = ExactResult.unknown("MISSING_OPEN_LOT_COST", FORMULA_VERSION)
        else:
            total_c = sum((l.remaining_cost_basis for l in open_lots if l.remaining_cost_basis is not None), Decimal("0"))
            st = ValueStatus.ESTIMATED if any(l.cost_status == ValueStatus.ESTIMATED for l in open_lots) else ValueStatus.ACTUAL
            rem_cost = ExactResult(value=total_c, status=st, formula_version=FORMULA_VERSION)

        avg_cost = calculate_average_cost(rem_cost.value, holding_qty, rem_cost.status)
        mv = calculate_market_value(current_price, holding_qty)
        upnl = calculate_unrealized_pnl(mv, rem_cost.value, rem_cost.status)
        uret = calculate_unrealized_return_pct(upnl, rem_cost.value, rem_cost.status)
        realized_cum = (
            ExactResult.unknown(realized_unknown_reason or "MISSING_REALIZED_INPUT", FORMULA_VERSION)
            if realized_status == ValueStatus.UNKNOWN
            else ExactResult(value=realized_sum, status=realized_status, formula_version=FORMULA_VERSION)
        )

        return FifoCalculationResult(
            holding_quantity=holding_qty,
            remaining_cost=rem_cost,
            avg_cost=avg_cost,
            realized_pnl_cum=realized_cum,
            market_value=mv,
            unrealized_pnl=upnl,
            unrealized_return_pct=uret,
            lots=lots,
            allocations=allocations,
            formula_version=FORMULA_VERSION,
        )
