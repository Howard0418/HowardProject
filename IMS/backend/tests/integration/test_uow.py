from decimal import Decimal
from pathlib import Path

import pytest

from ims.domain.ports.repositories import EnvironmentIsolationError
from ims.infrastructure.persistence.database import Base, build_sqlite_engine, create_session_factory
from ims.infrastructure.persistence.models import (
    BrokerAccountModel,
    BrokerModel,
    ExecutionModel,
    InstrumentModel,
    MarketModel,
    OutboxEventModel,
)
from ims.infrastructure.persistence.uow import SqlAlchemyUnitOfWork


def _seed_reference(session_factory) -> None:
    now = "2026-12-03T07:10:00.000000Z"
    with session_factory() as s:
        s.add(
            BrokerModel(
                id="brk-mock",
                broker_code="MOCK",
                display_name="Mock",
                adapter_type="MockBrokerAdapter",
                read_only_verified="CONFIRMED",
                is_enabled=1,
                created_at_utc=now,
                updated_at_utc=now,
            )
        )
        s.add(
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
        s.flush()
        s.add(
            BrokerAccountModel(
                id="acct-mock",
                broker_id="brk-mock",
                environment="mock",
                account_alias="Mock Account",
                account_type="MOCK",
                base_currency="TWD",
                data_source_type="MOCK_API",
                created_at_utc=now,
                updated_at_utc=now,
            )
        )
        s.add(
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
        s.commit()


def test_uow_atomic_commit_and_rollback(tmp_path: Path) -> None:
    engine = build_sqlite_engine(tmp_path / "ims_mock.db")
    try:
        Base.metadata.create_all(engine)
        sf = create_session_factory(engine)
        _seed_reference(sf)
        now = "2026-12-03T07:12:00.000000Z"

        # 1. Atomic commit of Execution + Outbox in BEGIN IMMEDIATE transaction
        with SqlAlchemyUnitOfWork(sf, "mock", immediate=True) as uow:
            uow.executions.add(
                ExecutionModel(
                    id="exec-1",
                    environment="mock",
                    account_id="acct-mock",
                    instrument_id="inst-2330",
                    source="MOCK_API",
                    external_execution_id="EXT-100",
                    side="BUY",
                    price=Decimal("1000"),
                    quantity=Decimal("100"),
                    gross_amount=Decimal("100000"),
                    currency="TWD",
                    trade_date="2026-12-03",
                    executed_at_utc=now,
                    received_at_utc=now,
                    created_at_utc=now,
                )
            )
            uow.outbox.enqueue(
                OutboxEventModel(
                    event_id="evt-1",
                    environment="mock",
                    event_type="ExecutionReceived",
                    aggregate_key="acct-mock:inst-2330",
                    idempotency_key="exec:acct-mock:EXT-100",
                    source="MOD-10",
                    payload_json='{"execution_id": "exec-1"}',
                    occurred_at_utc=now,
                    created_at_utc=now,
                )
            )
            uow.commit()

        with SqlAlchemyUnitOfWork(sf, "mock") as uow:
            assert uow.executions.exists_duplicate("mock", "acct-mock", "MOCK_API", "EXT-100") is True
            pending = uow.outbox.list_pending("mock")
            assert len(pending) == 1
            assert pending[0].event_id == "evt-1"

        # 2. Automatic rollback on exception leaves neither execution nor outbox
        with pytest.raises(RuntimeError, match="simulated crash"):
            with SqlAlchemyUnitOfWork(sf, "mock", immediate=True) as uow:
                uow.executions.add(
                    ExecutionModel(
                        id="exec-2",
                        environment="mock",
                        account_id="acct-mock",
                        instrument_id="inst-2330",
                        source="MOCK_API",
                        external_execution_id="EXT-200",
                        side="BUY",
                        price=Decimal("1010"),
                        quantity=Decimal("50"),
                        gross_amount=Decimal("50500"),
                        currency="TWD",
                        trade_date="2026-12-03",
                        executed_at_utc=now,
                        received_at_utc=now,
                        created_at_utc=now,
                    )
                )
                uow.outbox.enqueue(
                    OutboxEventModel(
                        event_id="evt-2",
                        environment="mock",
                        event_type="ExecutionReceived",
                        aggregate_key="acct-mock:inst-2330",
                        idempotency_key="exec:acct-mock:EXT-200",
                        source="MOD-10",
                        payload_json='{"execution_id": "exec-2"}',
                        occurred_at_utc=now,
                        created_at_utc=now,
                    )
                )
                raise RuntimeError("simulated crash")

        with SqlAlchemyUnitOfWork(sf, "mock") as uow:
            assert uow.executions.exists_duplicate("mock", "acct-mock", "MOCK_API", "EXT-200") is False
            assert len(uow.outbox.list_pending("mock")) == 1
    finally:
        engine.dispose()


def test_uow_blocks_cross_environment_writes(tmp_path: Path) -> None:
    engine = build_sqlite_engine(tmp_path / "ims_prod.db")
    try:
        Base.metadata.create_all(engine)
        sf = create_session_factory(engine)
        now = "2026-12-03T07:15:00.000000Z"

        with pytest.raises(EnvironmentIsolationError):
            with SqlAlchemyUnitOfWork(sf, "prod", immediate=True) as uow:
                uow.outbox.enqueue(
                    OutboxEventModel(
                        event_id="evt-bad",
                        environment="mock",
                        event_type="ExecutionReceived",
                        aggregate_key="bad",
                        idempotency_key="bad-key",
                        source="MOD-10",
                        payload_json="{}",
                        occurred_at_utc=now,
                        created_at_utc=now,
                    )
                )
    finally:
        engine.dispose()
