from decimal import Decimal
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import inspect
from sqlalchemy.exc import IntegrityError

from ims.infrastructure.persistence.database import Base, build_sqlite_engine, create_session_factory
from ims.infrastructure.persistence.models import (
    BackupRecordModel,
    BrokerAccountModel,
    BrokerModel,
    ExecutionModel,
    InstrumentModel,
    MarketModel,
)

EXPECTED_36_TABLES = {
    "users",
    "user_sessions",
    "system_settings",
    "audit_logs",
    "backup_records",
    "api_connection_states",
    "brokers",
    "broker_accounts",
    "markets",
    "market_calendar_days",
    "instruments",
    "api_sync_checkpoints",
    "import_batches",
    "orders",
    "order_status_history",
    "executions",
    "execution_corrections",
    "transactions",
    "tax_lots",
    "fifo_allocations",
    "weighted_avg_cost_ledger",
    "positions",
    "position_snapshots",
    "broker_reconciliations",
    "latest_quotes",
    "historical_quotes",
    "exchange_rates",
    "dividends",
    "corporate_actions",
    "portfolio_performance_metrics",
    "notification_channels",
    "notification_quotas",
    "notification_rules",
    "notification_queue_deliveries",
    "outbox_events",
    "outbox_processed_consumers",
}


def _alembic_config_for(db_path: Path) -> Config:
    backend_dir = Path(__file__).resolve().parents[2]
    cfg = Config(str(backend_dir / "alembic.ini"))
    cfg.set_main_option("script_location", str(backend_dir / "alembic"))
    cfg.set_main_option("sqlalchemy.url", f"sqlite:///{db_path.as_posix()}")
    return cfg


def test_orm_metadata_has_exact_36_tables() -> None:
    assert set(Base.metadata.tables.keys()) == EXPECTED_36_TABLES
    assert len(Base.metadata.tables) == 36


def test_alembic_upgrade_downgrade_and_constraints(tmp_path: Path) -> None:
    db_file = tmp_path / "ims_mock.db"
    cfg = _alembic_config_for(db_file)

    command.upgrade(cfg, "head")
    engine = build_sqlite_engine(db_file)
    try:
        tables = set(inspect(engine).get_table_names()) - {"alembic_version"}
        assert tables == EXPECTED_36_TABLES
    finally:
        engine.dispose()

    command.downgrade(cfg, "base")
    engine = build_sqlite_engine(db_file)
    try:
        tables = set(inspect(engine).get_table_names()) - {"alembic_version"}
        assert tables == set()
    finally:
        engine.dispose()

    command.upgrade(cfg, "head")
    engine = build_sqlite_engine(db_file)
    try:
        session_factory = create_session_factory(engine)
        now = "2026-12-03T07:00:00.000000Z"
        with session_factory() as session:
            session.add(
                BrokerModel(
                    id="brk-1",
                    broker_code="MOCK",
                    display_name="Mock Broker",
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
                    display_name="台灣證券交易所",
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
                    id="acct-1",
                    broker_id="brk-1",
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
                    id="inst-2330",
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
            session.add(
                ExecutionModel(
                    id="exec-1",
                    environment="mock",
                    account_id="acct-1",
                    instrument_id="inst-2330",
                    source="MOCK_API",
                    external_execution_id="EXT-001",
                    side="BUY",
                    price=Decimal("1000"),
                    quantity=Decimal("1000"),
                    gross_amount=Decimal("1000000"),
                    fee_amount=None,
                    fee_status="UNKNOWN",
                    tax_amount=Decimal("0"),
                    tax_status="ACTUAL",
                    currency="TWD",
                    trade_date="2026-12-03",
                    executed_at_utc=now,
                    received_at_utc=now,
                    created_at_utc=now,
                )
            )
            session.commit()

        # Verify UQ_executions_dedup blocks duplicate execution
        with session_factory() as session:
            session.add(
                ExecutionModel(
                    id="exec-dup",
                    environment="mock",
                    account_id="acct-1",
                    instrument_id="inst-2330",
                    source="MOCK_API",
                    external_execution_id="EXT-001",
                    side="BUY",
                    price=Decimal("1000"),
                    quantity=Decimal("1000"),
                    gross_amount=Decimal("1000000"),
                    currency="TWD",
                    trade_date="2026-12-03",
                    executed_at_utc=now,
                    received_at_utc=now,
                    created_at_utc=now,
                )
            )
            with pytest.raises(IntegrityError):
                session.commit()

        # Verify backup_no_secrets CHECK constraint
        with session_factory() as session:
            session.add(
                BackupRecordModel(
                    id="bak-bad",
                    environment="mock",
                    operation_type="BACKUP",
                    trigger_mode="MANUAL",
                    file_name="bad.db",
                    schema_revision="head",
                    contains_secrets=1,
                    status="FAILED",
                    started_at_utc=now,
                )
            )
            with pytest.raises(IntegrityError):
                session.commit()
    finally:
        engine.dispose()
