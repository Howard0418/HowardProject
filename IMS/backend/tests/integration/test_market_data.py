from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path

from ims.adapters.market_data import MockMarketDataAdapter
from ims.application.events import OutboxService
from ims.application.market_data import MarketDataService
from ims.application.portfolio import PortfolioService
from ims.application.transactions import TransactionService
from ims.infrastructure.cache import BoundedQuoteCache
from ims.infrastructure.calendar import get_market_session, is_us_dst_active
from ims.infrastructure.persistence.database import Base, build_sqlite_engine, create_session_factory
from ims.infrastructure.persistence.models import (
    BrokerAccountModel,
    BrokerModel,
    InstrumentModel,
    LatestQuoteModel,
    MarketModel,
    OutboxEventModel,
    PositionModel,
)


def test_us_dst_and_tw_market_calendar_sessions() -> None:
    # Summer EDT (July): 13:30 UTC == 09:30 AM New York -> REGULAR
    summer_open = datetime(2026, 7, 15, 13, 35, 0, tzinfo=timezone.utc)
    assert is_us_dst_active(summer_open) is True
    assert get_market_session("NASDAQ", summer_open) == "REGULAR"

    # Winter EST (January): 13:35 UTC == 08:35 AM New York -> PRE_MARKET; 14:35 UTC -> REGULAR
    winter_pre = datetime(2026, 1, 15, 13, 35, 0, tzinfo=timezone.utc)
    winter_reg = datetime(2026, 1, 15, 14, 35, 0, tzinfo=timezone.utc)
    assert is_us_dst_active(winter_pre) is False
    assert get_market_session("NASDAQ", winter_pre) == "PRE_MARKET"
    assert get_market_session("NASDAQ", winter_reg) == "REGULAR"

    # TWSE: 01:30 UTC == 09:30 Taipei (REGULAR); 06:00 UTC == 14:00 Taipei (CLOSED)
    tw_open = datetime(2026, 12, 3, 1, 30, 0, tzinfo=timezone.utc)
    tw_closed = datetime(2026, 12, 3, 6, 0, 0, tzinfo=timezone.utc)
    assert get_market_session("TWSE", tw_open) == "REGULAR"
    assert get_market_session("TWSE", tw_closed) == "CLOSED"
    assert get_market_session("TWSE", tw_open, holidays={"2026-12-03"}) == "CLOSED"


def test_market_data_ingest_pnl_update_and_stale_detection(tmp_path: Path) -> None:
    engine = build_sqlite_engine(tmp_path / "ims_mock.db")
    try:
        Base.metadata.create_all(engine)
        sf = create_session_factory(engine)
        now_open = datetime(2026, 12, 3, 2, 0, 0, tzinfo=timezone.utc)  # 10:00 Taipei (REGULAR)
        now_str = "2026-12-03T02:00:00.000000Z"

        outbox = OutboxService("mock")
        cache = BoundedQuoteCache(max_entries=2)
        mkt = MockMarketDataAdapter()
        mkt.connect()

        with sf() as session:
            session.add(BrokerModel(id="b1", broker_code="MOCK", display_name="Mock", adapter_type="MockBrokerAdapter", read_only_verified="CONFIRMED", is_enabled=1, created_at_utc=now_str, updated_at_utc=now_str))
            session.add(MarketModel(market_code="TWSE", display_name="TWSE", country_code="TW", timezone="Asia/Taipei", default_currency="TWD", color_convention="RED_UP_GREEN_DOWN", regular_open_local="09:00", regular_close_local="13:30"))
            session.flush()
            session.add(BrokerAccountModel(id="a1", broker_id="b1", environment="mock", account_alias="Mock", account_type="MOCK", base_currency="TWD", data_source_type="MOCK_API", created_at_utc=now_str, updated_at_utc=now_str))
            session.add(InstrumentModel(id="i2330", market_code="TWSE", symbol="2330", name_zh="台積電", asset_type="STOCK", currency="TWD", created_at_utc=now_str, updated_at_utc=now_str))
            session.flush()

            TransactionService(session, "mock").record_transaction(
                account_id="a1",
                instrument_id="i2330",
                tx_type="BUY",
                quantity_delta=Decimal("1000"),
                unit_price=Decimal("1000"),
                fee_amount=Decimal("0"),
                fee_status="ACTUAL",
                tax_amount=Decimal("0"),
                tax_status="ACTUAL",
                currency="TWD",
                trade_date="2026-12-01",
                effective_at_utc="2026-12-01T01:00:00.000000Z",
            )
            PortfolioService(session, "mock").rebuild_position(account_id="a1", instrument_id="i2330")

            svc = MarketDataService(session, "mock", outbox, cache)
            snap = mkt.set_quote(
                market_code="TWSE",
                symbol="2330",
                currency="TWD",
                last_price=Decimal("1100"),
                prev_close=Decimal("1050"),
                quote_time_utc=now_str,
                received_at_utc=now_str,
            )
            _, updated = svc.ingest_quote(snap, "i2330")
            assert updated == 1
            assert cache.get("i2330") is not None

            pos = session.query(PositionModel).first()
            assert pos is not None
            assert pos.market_value == Decimal("1100000")
            assert pos.wac_unrealized_pnl == Decimal("100000")
            assert pos.daily_pnl == Decimal("50000")

            # 10 minutes later during CLOSED hours (14:00 Taipei) -> NOT marked stale
            closed_check = svc.detect_stale_quotes(
                now_utc=datetime(2026, 12, 3, 6, 0, 0, tzinfo=timezone.utc),
                stale_threshold_seconds=180,
            )
            assert closed_check == []

            # 5 minutes later during REGULAR hours (10:05 Taipei) -> marked stale + emits QuoteStale!
            stale_ids = svc.detect_stale_quotes(
                now_utc=datetime(2026, 12, 3, 2, 5, 0, tzinfo=timezone.utc),
                stale_threshold_seconds=180,
            )
            assert stale_ids == ["i2330"]
            q_row = session.get(LatestQuoteModel, "i2330")
            assert q_row is not None and q_row.is_stale == 1
            assert any(e.event_type == "QuoteStale" for e in session.query(OutboxEventModel).all())
            session.commit()
    finally:
        engine.dispose()
