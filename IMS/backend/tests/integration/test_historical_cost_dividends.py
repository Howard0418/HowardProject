from decimal import Decimal
from pathlib import Path

from ims.application.dividends import DividendService
from ims.application.historical_cost import HistoricalCostService
from ims.application.portfolio import PortfolioService
from ims.application.transactions import TransactionService
from ims.infrastructure.persistence.database import Base, build_sqlite_engine, create_session_factory
from ims.infrastructure.persistence.models import (
    BrokerAccountModel,
    BrokerModel,
    HistoricalQuoteModel,
    InstrumentModel,
    MarketModel,
)


def test_dividends_drip_and_historical_cost_report(tmp_path: Path) -> None:
    engine = build_sqlite_engine(tmp_path / "ims_mock.db")
    try:
        Base.metadata.create_all(engine)
        sf = create_session_factory(engine)
        now = "2026-12-03T08:10:00.000000Z"

        with sf() as session:
            session.add(BrokerModel(id="b1", broker_code="MOCK", display_name="Mock", adapter_type="MockBrokerAdapter", read_only_verified="CONFIRMED", is_enabled=1, created_at_utc=now, updated_at_utc=now))
            session.add(MarketModel(market_code="TWSE", display_name="TWSE", country_code="TW", timezone="Asia/Taipei", default_currency="TWD", color_convention="RED_UP_GREEN_DOWN", regular_open_local="09:00", regular_close_local="13:30"))
            session.flush()
            session.add(BrokerAccountModel(id="a1", broker_id="b1", environment="mock", account_alias="Mock", account_type="MOCK", base_currency="TWD", data_source_type="MOCK_API", created_at_utc=now, updated_at_utc=now))
            session.add(InstrumentModel(id="i0050", market_code="TWSE", symbol="0050", name_zh="元大台灣50", asset_type="ETF", currency="TWD", created_at_utc=now, updated_at_utc=now))
            session.flush()

            tx_svc = TransactionService(session, "mock")
            tx_svc.record_transaction(
                account_id="a1",
                instrument_id="i0050",
                tx_type="BUY",
                quantity_delta=Decimal("1000"),
                unit_price=Decimal("180"),
                fee_amount=Decimal("150"),
                fee_status="ACTUAL",
                tax_amount=Decimal("0"),
                tax_status="ACTUAL",
                currency="TWD",
                trade_date="2026-01-10",
                effective_at_utc="2026-01-10T01:00:00.000000Z",
            )

            div_svc = DividendService(session, "mock")
            est_div = div_svc.schedule_dividend(
                account_id="a1",
                instrument_id="i0050",
                ex_dividend_date="2026-07-15",
                payment_date="2026-08-10",
                eligible_quantity=Decimal("1000"),
                cash_per_share=Decimal("3.0"),
                currency="TWD",
            )
            assert est_div.estimated_gross_amount == Decimal("3000.0")
            # Estimated dividend must NOT appear in annual paid summary
            assert div_svc.get_annual_paid_summary("a1") == {}

            paid = div_svc.confirm_payout(est_div.id, actual_gross_amount=Decimal("3000"), withholding_tax=Decimal("10"))
            assert paid.actual_net_amount == Decimal("2990")
            assert div_svc.get_annual_paid_summary("a1") == {"2026": {"TWD": Decimal("2990")}}

            # Record DRIP reinvestment -> creates a 2nd tax lot on rebuild
            div_svc.record_drip_reinvestment(
                paid.id,
                reinvested_quantity=Decimal("15"),
                reinvested_unit_price=Decimal("199"),
                trade_date="2026-08-11",
                effective_at_utc="2026-08-11T01:00:00.000000Z",
            )
            PortfolioService(session, "mock").rebuild_position(account_id="a1", instrument_id="i0050", current_price=Decimal("200"))

            session.add(
                HistoricalQuoteModel(
                    id="hq1",
                    instrument_id="i0050",
                    timeframe="1D",
                    trade_date="2026-01-10",
                    close_price=Decimal("180"),
                    currency="TWD",
                    source="MOCK_QUOTE",
                    received_at_utc=now,
                )
            )
            session.add(
                HistoricalQuoteModel(
                    id="hq2",
                    instrument_id="i0050",
                    timeframe="1D",
                    trade_date="2026-08-11",
                    close_price=Decimal("199"),
                    currency="TWD",
                    source="MOCK_QUOTE",
                    received_at_utc=now,
                )
            )
            session.flush()

            report = HistoricalCostService(session, "mock").build_report(
                account_id="a1",
                instrument_id="i0050",
                range_code="CUSTOM",
                date_from="2026-01-01",
                date_to="2026-09-01",
                current_price_override=Decimal("200"),
            )
            assert len(report.lot_comparisons) == 2
            assert report.lot_comparisons[0].buy_quantity == Decimal("1000")
            assert report.lot_comparisons[1].buy_quantity == Decimal("15")
            assert len(report.price_series) == 2
            assert len(report.trade_markers) == 2
            assert report.trade_markers[1].tx_type == "DRIP"
            session.commit()
    finally:
        engine.dispose()
