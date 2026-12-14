from decimal import Decimal
from pathlib import Path

from ims.adapters.fx import MockExchangeRateAdapter
from ims.application.fx import ExchangeRateService
from ims.application.performance import PerformanceService
from ims.application.performance.service import HoldingSlice
from ims.domain.calculation.performance import (
    CashFlowPoint,
    SubPeriodPoint,
    calculate_concentration_hhi,
    calculate_max_drawdown,
    calculate_twr,
    calculate_xirr,
)
from ims.domain.models.core import ValueStatus
from ims.infrastructure.persistence.database import Base, build_sqlite_engine, create_session_factory


def test_xirr_twr_max_drawdown_and_hhi() -> None:
    # Exact 1-year 10% return -> XIRR = 10%
    xirr = calculate_xirr(
        [
            CashFlowPoint("2025-01-01", Decimal("-100000")),
            CashFlowPoint("2026-01-01", Decimal("110000")),
        ]
    )
    assert xirr.status == ValueStatus.ACTUAL and xirr.value is not None
    assert abs(xirr.value - Decimal("10")) < Decimal("0.01")

    # Insufficient cashflows -> UNKNOWN
    assert calculate_xirr([CashFlowPoint("2026-01-01", Decimal("-100"))]).status == ValueStatus.UNKNOWN

    # TWR: +10% then -10% -> -1%
    twr = calculate_twr(
        [
            SubPeriodPoint(Decimal("100"), Decimal("110")),
            SubPeriodPoint(Decimal("110"), Decimal("99")),
        ]
    )
    assert twr.status == ValueStatus.ACTUAL and twr.value == Decimal("-1")

    # Max Drawdown: 100 -> 125 -> 100 (-20%) -> 130
    mdd = calculate_max_drawdown([Decimal("100"), Decimal("125"), Decimal("100"), Decimal("130")])
    assert mdd.status == ValueStatus.ACTUAL and mdd.value == Decimal("-20")

    # Equal 2-holding HHI = 0.5
    hhi = calculate_concentration_hhi([Decimal("500"), Decimal("500")])
    assert hhi.status == ValueStatus.ACTUAL and hhi.value == Decimal("0.5")


def test_fx_service_and_allocation_unknown_handling(tmp_path: Path) -> None:
    engine = build_sqlite_engine(tmp_path / "ims_mock.db")
    try:
        Base.metadata.create_all(engine)
        sf = create_session_factory(engine)
        mock_fx = MockExchangeRateAdapter()
        mock_fx.seed_defaults()

        with sf() as session:
            fx_svc = ExchangeRateService(session, adapter=mock_fx)
            usd_twd = fx_svc.get_latest_rate("USD", "TWD")
            assert usd_twd.value == Decimal("32.0000")
            assert fx_svc.get_latest_rate("EUR", "TWD").status == ValueStatus.UNKNOWN

        holdings = [
            HoldingSlice("2330", "TWSE", "STOCK", "TWD", "半導體", Decimal("600000")),
            HoldingSlice("VOO", "NYSE", "ETF", "USD", None, Decimal("400000")),
        ]
        sectors = PerformanceService.build_allocation(holdings, "sector")
        assert {s.key for s in sectors} == {"半導體", "UNKNOWN"}
        assert sectors[0].weight_pct == Decimal("60")
        assert sectors[1].weight_pct == Decimal("40")
        assert PerformanceService.compute_concentration(holdings).value == Decimal("0.52")
    finally:
        engine.dispose()
