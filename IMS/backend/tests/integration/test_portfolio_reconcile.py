from decimal import Decimal
from pathlib import Path

from ims.application.corporate_actions import CorporateActionService
from ims.application.portfolio import PortfolioService
from ims.application.transactions import TransactionService
from ims.domain.models.core import BrokerPositionSnapshot
from ims.infrastructure.persistence.database import Base, build_sqlite_engine, create_session_factory
from ims.infrastructure.persistence.models import (
    BrokerAccountModel,
    BrokerModel,
    InstrumentModel,
    MarketModel,
)


def test_portfolio_rebuild_split_and_broker_reconciliation(tmp_path: Path) -> None:
    engine = build_sqlite_engine(tmp_path / "ims_mock.db")
    try:
        Base.metadata.create_all(engine)
        sf = create_session_factory(engine)
        now = "2026-12-03T08:00:00.000000Z"

        with sf() as session:
            session.add(
                BrokerModel(
                    id="b1",
                    broker_code="MOCK",
                    display_name="Mock",
                    adapter_type="MockBrokerAdapter",
                    read_only_verified="CONFIRMED",
                    is_enabled=1,
                    created_at_utc=now,
                    updated_at_utc=now,
                )
            )
            session.add(
                MarketModel(
                    market_code="TWSE",
                    display_name="TWSE",
                    country_code="TW",
                    timezone="Asia/Taipei",
                    default_currency="TWD",
                    color_convention="RED_UP_GREEN_DOWN",
                    regular_open_local="09:00",
                    regular_close_local="13:30",
                )
            )
            session.flush()
            session.add(
                BrokerAccountModel(
                    id="a1",
                    broker_id="b1",
                    environment="mock",
                    account_alias="Mock TW",
                    account_type="MOCK",
                    base_currency="TWD",
                    data_source_type="MOCK_API",
                    created_at_utc=now,
                    updated_at_utc=now,
                )
            )
            session.add(
                InstrumentModel(
                    id="i2330",
                    market_code="TWSE",
                    symbol="2330",
                    name_zh="台積電",
                    asset_type="STOCK",
                    currency="TWD",
                    created_at_utc=now,
                    updated_at_utc=now,
                )
            )
            session.flush()

            tx_svc = TransactionService(session, "mock")
            tx_svc.record_transaction(
                account_id="a1",
                instrument_id="i2330",
                tx_type="BUY",
                quantity_delta=Decimal("1000"),
                unit_price=Decimal("1000"),
                fee_amount=Decimal("855"),
                fee_status="ACTUAL",
                tax_amount=Decimal("0"),
                tax_status="ACTUAL",
                currency="TWD",
                trade_date="2026-01-05",
                effective_at_utc="2026-01-05T01:00:00.000000Z",
            )
            tx_svc.record_transaction(
                account_id="a1",
                instrument_id="i2330",
                tx_type="BUY",
                quantity_delta=Decimal("1000"),
                unit_price=Decimal("1100"),
                fee_amount=Decimal("940"),
                fee_status="ACTUAL",
                tax_amount=Decimal("0"),
                tax_status="ACTUAL",
                currency="TWD",
                trade_date="2026-02-05",
                effective_at_utc="2026-02-05T01:00:00.000000Z",
            )
            tx_svc.record_transaction(
                account_id="a1",
                instrument_id="i2330",
                tx_type="SELL",
                quantity_delta=Decimal("-1000"),
                unit_price=Decimal("1200"),
                fee_amount=Decimal("1026"),
                fee_status="ACTUAL",
                tax_amount=Decimal("3600"),
                tax_status="ACTUAL",
                currency="TWD",
                trade_date="2026-03-05",
                effective_at_utc="2026-03-05T01:00:00.000000Z",
            )

            pf_svc = PortfolioService(session, "mock")
            pos = pf_svc.rebuild_position(account_id="a1", instrument_id="i2330", current_price=Decimal("1250"))
            assert pos.holding_quantity == Decimal("1000")
            assert pos.wac_avg_cost == Decimal("1050.8975")
            assert pos.fifo_avg_cost == Decimal("1100.94")

            # Register a 2-for-1 split on 2026-04-01 and verify total cost conserved
            ca_svc = CorporateActionService(session, "mock")
            ca_svc.register_action(
                instrument_id="i2330",
                market_code="TWSE",
                symbol="2330",
                action_type="SPLIT",
                effective_date="2026-04-01",
                ratio_numerator=Decimal("2"),
                ratio_denominator=Decimal("1"),
            )
            pos_split = pf_svc.rebuild_position(account_id="a1", instrument_id="i2330", current_price=Decimal("625"))
            assert pos_split.holding_quantity == Decimal("2000")
            assert pos_split.wac_remaining_cost == Decimal("1050897.5")
            assert pos_split.fifo_remaining_cost == Decimal("1100940")

            # Reconcile with mismatched broker snapshot — does NOT overwrite IMS holding_quantity!
            rec = pf_svc.reconcile_with_broker_snapshot(
                account_id="a1",
                instrument_id="i2330",
                broker_snapshot=BrokerPositionSnapshot(
                    environment="mock",
                    account_id="a1",
                    market_code="TWSE",
                    symbol="2330",
                    source="MOCK_API",
                    quantity=Decimal("1900"),
                    available_quantity=Decimal("1900"),
                    broker_avg_cost=Decimal("530"),
                    currency="TWD",
                    as_of_utc=now,
                ),
            )
            assert rec.status == "MISMATCH"
            assert rec.quantity_diff == Decimal("-100")
            assert pos_split.holding_quantity == Decimal("2000")
            assert pos_split.broker_reported_quantity == Decimal("1900")
            session.commit()
    finally:
        engine.dispose()
