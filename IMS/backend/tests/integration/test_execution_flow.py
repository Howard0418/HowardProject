from decimal import Decimal
from pathlib import Path

from ims.application.events import OutboxService
from ims.application.executions import ExecutionMonitoringService
from ims.domain.models.core import ExecutionEvent
from ims.infrastructure.persistence.database import Base, build_sqlite_engine, create_session_factory
from ims.infrastructure.persistence.models import (
    BrokerAccountModel,
    BrokerModel,
    InstrumentModel,
    MarketModel,
    OrderModel,
    OutboxEventModel,
    PositionModel,
)


def test_execution_flow_partial_fills_dedup_and_correction(tmp_path: Path) -> None:
    engine = build_sqlite_engine(tmp_path / "ims_mock.db")
    try:
        Base.metadata.create_all(engine)
        sf = create_session_factory(engine)
        now = "2026-12-03T08:40:00.000000Z"
        outbox = OutboxService("mock")

        with sf() as session:
            session.add(BrokerModel(id="b1", broker_code="MOCK", display_name="Mock", adapter_type="MockBrokerAdapter", read_only_verified="CONFIRMED", is_enabled=1, created_at_utc=now, updated_at_utc=now))
            session.add(MarketModel(market_code="TWSE", display_name="TWSE", country_code="TW", timezone="Asia/Taipei", default_currency="TWD", color_convention="RED_UP_GREEN_DOWN", regular_open_local="09:00", regular_close_local="13:30"))
            session.flush()
            session.add(BrokerAccountModel(id="a1", broker_id="b1", environment="mock", account_alias="Mock", account_type="MOCK", base_currency="TWD", data_source_type="MOCK_API", created_at_utc=now, updated_at_utc=now))
            session.add(InstrumentModel(id="i2330", market_code="TWSE", symbol="2330", name_zh="台積電", asset_type="STOCK", currency="TWD", created_at_utc=now, updated_at_utc=now))
            session.flush()
            session.add(
                OrderModel(
                    id="ord-1",
                    environment="mock",
                    account_id="a1",
                    instrument_id="i2330",
                    source="MOCK_API",
                    external_order_id="MORD-1",
                    side="BUY",
                    order_price=Decimal("1000"),
                    order_quantity=Decimal("1000"),
                    filled_quantity=Decimal("0"),
                    currency="TWD",
                    status="OPEN",
                    trade_date="2026-12-03",
                    ordered_at_utc=now,
                    received_at_utc=now,
                    updated_at_utc=now,
                )
            )
            session.flush()

            svc = ExecutionMonitoringService(session, "mock", outbox)

            fill1 = ExecutionEvent(
                environment="mock",
                account_id="a1",
                market_code="TWSE",
                symbol="2330",
                source="MOCK_API",
                external_execution_id="EX-P1",
                external_order_id="MORD-1",
                side="BUY",
                price=Decimal("1000"),
                quantity=Decimal("600"),
                gross_amount=Decimal("600000"),
                fee_amount=None,
                fee_status="UNKNOWN",
                tax_amount=Decimal("0"),
                tax_status="ACTUAL",
                currency="TWD",
                trade_date="2026-12-03",
                executed_at_utc="2026-12-03T01:05:00.000000Z",
                received_at_utc=now,
            )
            r1 = svc.ingest_execution(fill1, instrument_id="i2330")
            assert r1.inserted is True and r1.duplicate is False and r1.order_status == "PARTIALLY_FILLED"

            # Duplicate delivery MUST be idempotently skipped (AC-03)
            r1_dup = svc.ingest_execution(fill1, instrument_id="i2330")
            assert r1_dup.inserted is False and r1_dup.duplicate is True

            # 2nd partial fill completes order -> FILLED (AC-04)
            fill2 = ExecutionEvent(
                environment="mock",
                account_id="a1",
                market_code="TWSE",
                symbol="2330",
                source="MOCK_API",
                external_execution_id="EX-P2",
                external_order_id="MORD-1",
                side="BUY",
                price=Decimal("1010"),
                quantity=Decimal("400"),
                gross_amount=Decimal("404000"),
                fee_amount=Decimal("345"),
                fee_status="ACTUAL",
                tax_amount=Decimal("0"),
                tax_status="ACTUAL",
                currency="TWD",
                trade_date="2026-12-03",
                executed_at_utc="2026-12-03T01:06:00.000000Z",
                received_at_utc=now,
            )
            r2 = svc.ingest_execution(fill2, instrument_id="i2330")
            assert r2.inserted is True and r2.order_status == "FILLED"

            ord_row = session.get(OrderModel, "ord-1")
            assert ord_row is not None
            assert ord_row.filled_quantity == Decimal("1000")
            assert ord_row.avg_filled_price == Decimal("1004")

            pos = session.query(PositionModel).first()
            assert pos is not None and pos.holding_quantity == Decimal("1000")
            # Because fill1 fee was UNKNOWN, total cost MUST be None (not defaulted to 0!)
            assert pos.wac_remaining_cost is None

            # Finalize fill1 fee via execution correction -> cost becomes exact!
            assert r1.execution_id is not None
            corr = svc.correct_execution(
                r1.execution_id,
                new_fee_amount=Decimal("513"),
                new_fee_status="ACTUAL",
                reason="BROKER_SETTLEMENT_FEE_CONFIRMED",
            )
            assert corr.original_execution_id == r1.execution_id
            session.refresh(pos)
            assert pos.wac_remaining_cost == Decimal("1004858")  # 600000 + 513 + 404000 + 345
            assert pos.fifo_remaining_cost == Decimal("1004858")

            # Verify outbox received exactly 2 ExecutionReceived (not 3!) + 1 ExecutionCorrected
            exec_events = [e.event_type for e in session.query(OutboxEventModel).all()]
            assert exec_events.count("ExecutionReceived") == 2
            assert exec_events.count("ExecutionCorrected") == 1
            session.commit()
    finally:
        engine.dispose()
