"""Core SQLAlchemy Repositories enforcing environment isolation."""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from ims.domain.ports.repositories import Environment, EnvironmentIsolationError
from ims.infrastructure.persistence.models import (
    AuditLogModel,
    BrokerAccountModel,
    ExecutionModel,
    OrderModel,
    OrderStatusHistoryModel,
    OutboxEventModel,
)


def _assert_environment(entity: object, expected_env: Environment) -> None:
    entity_env = getattr(entity, "environment", None)
    if entity_env is not None and entity_env != expected_env:
        raise EnvironmentIsolationError(
            f"Blocked cross-environment write: entity environment={entity_env!r} != uow environment={expected_env!r}"
        )


class SqlAlchemyAccountRepository:
    def __init__(self, session: Session, environment: Environment) -> None:
        self._session = session
        self._env = environment

    def get_by_id(self, account_id: str) -> BrokerAccountModel | None:
        stmt = select(BrokerAccountModel).where(
            BrokerAccountModel.id == account_id,
            BrokerAccountModel.environment == self._env,
        )
        return self._session.execute(stmt).scalar_one_or_none()

    def list_active(self, environment: Environment) -> list[BrokerAccountModel]:
        if environment != self._env:
            raise EnvironmentIsolationError("Cross-environment query is forbidden.")
        stmt = select(BrokerAccountModel).where(
            BrokerAccountModel.environment == self._env,
            BrokerAccountModel.is_active == 1,
        )
        return list(self._session.execute(stmt).scalars().all())

    def add(self, account: BrokerAccountModel) -> None:
        _assert_environment(account, self._env)
        self._session.add(account)


class SqlAlchemyOrderRepository:
    def __init__(self, session: Session, environment: Environment) -> None:
        self._session = session
        self._env = environment

    def get_by_external_id(
        self, environment: Environment, account_id: str, source: str, external_order_id: str
    ) -> OrderModel | None:
        if environment != self._env:
            raise EnvironmentIsolationError("Cross-environment query is forbidden.")
        stmt = select(OrderModel).where(
            OrderModel.environment == self._env,
            OrderModel.account_id == account_id,
            OrderModel.source == source,
            OrderModel.external_order_id == external_order_id,
        )
        return self._session.execute(stmt).scalar_one_or_none()

    def add(self, order: OrderModel) -> None:
        _assert_environment(order, self._env)
        self._session.add(order)

    def add_history(self, history: OrderStatusHistoryModel) -> None:
        self._session.add(history)


class SqlAlchemyExecutionRepository:
    def __init__(self, session: Session, environment: Environment) -> None:
        self._session = session
        self._env = environment

    def exists_duplicate(
        self, environment: Environment, account_id: str, source: str, external_execution_id: str
    ) -> bool:
        if environment != self._env:
            raise EnvironmentIsolationError("Cross-environment query is forbidden.")
        stmt = select(ExecutionModel.id).where(
            ExecutionModel.environment == self._env,
            ExecutionModel.account_id == account_id,
            ExecutionModel.source == source,
            ExecutionModel.external_execution_id == external_execution_id,
        )
        return self._session.execute(stmt).scalar_one_or_none() is not None

    def add(self, execution: ExecutionModel) -> None:
        _assert_environment(execution, self._env)
        self._session.add(execution)

    def list_by_order(self, order_id: str) -> list[ExecutionModel]:
        stmt = (
            select(ExecutionModel)
            .where(
                ExecutionModel.environment == self._env,
                ExecutionModel.order_id == order_id,
                ExecutionModel.is_superseded == 0,
            )
            .order_by(ExecutionModel.executed_at_utc.asc())
        )
        return list(self._session.execute(stmt).scalars().all())


class SqlAlchemyOutboxRepository:
    def __init__(self, session: Session, environment: Environment) -> None:
        self._session = session
        self._env = environment

    def exists_idempotency_key(self, environment: Environment, idempotency_key: str) -> bool:
        if environment != self._env:
            raise EnvironmentIsolationError("Cross-environment query is forbidden.")
        stmt = select(OutboxEventModel.sequence_id).where(
            OutboxEventModel.environment == self._env,
            OutboxEventModel.idempotency_key == idempotency_key,
        )
        return self._session.execute(stmt).scalar_one_or_none() is not None

    def enqueue(self, outbox_event: OutboxEventModel) -> None:
        _assert_environment(outbox_event, self._env)
        self._session.add(outbox_event)

    def list_pending(self, environment: Environment, limit: int = 50) -> list[OutboxEventModel]:
        if environment != self._env:
            raise EnvironmentIsolationError("Cross-environment query is forbidden.")
        stmt = (
            select(OutboxEventModel)
            .where(
                OutboxEventModel.environment == self._env,
                OutboxEventModel.status.in_(["PENDING", "RETRY_SCHEDULED"]),
            )
            .order_by(OutboxEventModel.sequence_id.asc())
            .limit(limit)
        )
        return list(self._session.execute(stmt).scalars().all())


class SqlAlchemyAuditLogRepository:
    def __init__(self, session: Session, environment: Environment) -> None:
        self._session = session
        self._env = environment

    def append(self, audit_log: AuditLogModel) -> None:
        _assert_environment(audit_log, self._env)
        self._session.add(audit_log)

    def list_recent(self, environment: Environment, limit: int = 100) -> list[AuditLogModel]:
        if environment != self._env:
            raise EnvironmentIsolationError("Cross-environment query is forbidden.")
        stmt = (
            select(AuditLogModel)
            .where(AuditLogModel.environment == self._env)
            .order_by(AuditLogModel.id.desc())
            .limit(limit)
        )
        return list(self._session.execute(stmt).scalars().all())
