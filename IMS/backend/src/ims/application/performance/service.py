"""MOD-17 Portfolio Performance & Allocation Analytics Service (FR-012)."""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal, localcontext

from ims.domain.calculation.performance import calculate_concentration_hhi
from ims.domain.models.core import ExactResult


@dataclass(frozen=True)
class HoldingSlice:
    symbol: str
    market_code: str
    asset_type: str
    currency: str
    sector: str | None
    market_value_base: Decimal


@dataclass(frozen=True)
class AllocationItem:
    key: str
    market_value: Decimal
    weight_pct: Decimal


class PerformanceService:
    """Computes currency, market, asset_type, sector allocations & HHI concentration."""

    @staticmethod
    def build_allocation(holdings: list[HoldingSlice], dimension: str) -> list[AllocationItem]:
        buckets: dict[str, Decimal] = {}
        for h in holdings:
            if h.market_value_base <= 0:
                continue
            if dimension == "sector":
                key = h.sector.strip() if (h.sector and h.sector.strip()) else "UNKNOWN"
            elif dimension == "currency":
                key = h.currency
            elif dimension == "market":
                key = h.market_code
            elif dimension == "asset_type":
                key = h.asset_type
            else:
                raise ValueError(f"Unsupported allocation dimension: {dimension}")
            buckets[key] = buckets.get(key, Decimal("0")) + h.market_value_base

        total = sum(buckets.values(), Decimal("0"))
        if total <= 0:
            return []
        with localcontext() as ctx:
            ctx.prec = 28
            items = [
                AllocationItem(key=k, market_value=v, weight_pct=(v / total) * Decimal("100"))
                for k, v in buckets.items()
            ]
        return sorted(items, key=lambda x: x.market_value, reverse=True)

    @staticmethod
    def compute_concentration(holdings: list[HoldingSlice]) -> ExactResult:
        return calculate_concentration_hhi([h.market_value_base for h in holdings])
