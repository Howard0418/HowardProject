from decimal import Decimal
from pathlib import Path

from ims.adapters.brokers import MockBrokerAdapter
from ims.application.accounts import AccountService
from ims.application.broker import BrokerIntegrationService
from ims.application.events import OutboxService
from ims.application.orders import OrderMonitoringService
from ims.domain.models.core import ExecutionEvent
from ims.infrastructure.persistence.database import Base, build_sqlite_engine, create_session_factory
from ims.infrastructure.persistence.models import BrokerModel, InstrumentModel, MarketModel, OutboxEventModel


def test_broker_disconnect_reconnect_backfill_and_order_history(tmp_path: Path) -> None:
    engine = build_sqlite_engine(tmp_path / "ims_mock.db")
    try:
        Base.metadata.create_all(engine)
        sf = create_session_factory(engine)
        now = "2026-12-03T08:30:00.000000Z"

        broker = MockBrokerAdapter()
        outbox = OutboxService("mock")

        with sf() as session:
            session.add(BrokerModel(id="b1", broker_code="MOCK", display_name="Mock", adapter_type="MockBrokerAdapter", read_only_verified="CONFIRMED", is_enabled=1, created_at_utc=now, updated_at_utc=now))
            session.add(MarketModel(market_code="TWSE", display_name="TWSE", country_code="TW", timezone="Asia/Taipei", default_currency="TWD", color_convention="RED_UP_GREEN_DOWN", regular_open_local="09:00", regular_close_local="13:30"))
            session.add(MarketModel(market_code="NASDAQ", display_name="NASDAQ", country_code="US", timezone="America/New_York", default_currency="USD", color_convention="GREEN_UP_RED_DOWN", regular_open_local="09:30", regular_close_local="16:00"))
            session.flush()
            session.add(InstrumentModel(id="i2330", market_code="TWSE", symbol="2330", name_zh="台積電", asset_type="STOCK", currency="TWD", created_at_utc=now, updated_at_utc=now))
            session.add(InstrumentModel(id="i0050", market_code="TWSE", symbol="0050", name_zh="台灣50", asset_type="ETF", currency="TWD", created_at_utc=now, updated_at_utc=now))
            session.add(InstrumentModel(id="iaapl", market_code="NASDAQ", symbol="AAPL", name_en="Apple", asset_type="STOCK", currency="USD", created_at_utc=now, updated_at_utc=now))

            acct = AccountService(session, "mock").create_account(
                broker_id="b1",
                account_alias="Mock 台美帳戶",
                account_type="MOCK",
                base_currency="TWD",
                data_source_type="MOCK_API",
                raw_account_no="1234567890",
            )
            assert acct.masked_account_no == "****7890"
            broker.seed_synthetic_scenario(acct.id)

            svc = BrokerIntegrationService(session, "mock", broker, outbox)

            # 1. Sync while disconnected triggers ConnectionLost & SyncFailed
            execs_fail, cursor0 = svc.sync_account(acct.id)
            assert execs_fail == [] and cursor0 is None
            events = [e.event_type for e in session.query(OutboxEventModel).all()]
            assert "ConnectionLost" in events and "SyncFailed" in events

            # 2. Reconnect triggers ConnectionRestored + SyncCompleted + OrderUpdated history
            broker.connect()
            execs1, cursor1 = svc.sync_account(acct.id)
            assert len(execs1) == 3 and cursor1 == "3"
            events2 = [e.event_type for e in session.query(OutboxEventModel).all()]
            assert "ConnectionRestored" in events2 and "SyncCompleted" in events2 and "OrderUpdated" in events2

            # Verify order history exists
            order_rows = OrderMonitoringService(session, "mock", outbox)
            from ims.infrastructure.persistence.models import OrderModel
            first_order = session.query(OrderModel).first()
            assert first_order is not None
            assert len(order_rows.get_order_history(first_order.id)) == 1

            # 3. Offline execution injected -> next sync fetches ONLY new execution from cursor
            broker.inject_execution(
                acct.id,
                ExecutionEvent(
                    environment="mock",
                    account_id=acct.id,
                    market_code="TWSE",
                    symbol="0050",
                    source="MOCK_API",
                    external_execution_id="MEXEC-BACKFILL",
                    side="BUY",
                    price=Decimal("186"),
                    quantity=Decimal("100"),
                    gross_amount=Decimal("18600"),
                    fee_amount=Decimal("20"),
                    fee_status="ACTUAL",
                    tax_amount=Decimal("0"),
                    tax_status="ACTUAL",
                    currency="TWD",
                    trade_date="2026-12-03",
                    executed_at_utc=now,
                    received_at_utc=now,
                ),
            )
            execs2, cursor2 = svc.sync_account(acct.id)
            assert len(execs2) == 1 and execs2[0].external_execution_id == "MEXEC-BACKFILL" and cursor2 == "4"
            session.commit()
    finally:
        engine.dispose()
