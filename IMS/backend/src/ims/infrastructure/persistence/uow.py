"""SQLAlchemy Unit of Work with BEGIN IMMEDIATE and strict Mock/Prod isolation."""

from __future__ import annotations

from typing import Any

from sqlalchemy import text
from sqlalchemy.orm import Session, sessionmaker

from ims.domain.ports.repositories import Environment, EnvironmentIsolationError
from ims.infrastructure.persistence.repositories.core import (
    SqlAlchemyAccountRepository,
    SqlAlchemyAuditLogRepository,
    SqlAlchemyExecutionRepository,
    SqlAlchemyOrderRepository,
    SqlAlchemyOutboxRepository,
)


class SqlAlchemyUnitOfWork:
    """Atomic Unit of Work enforcing environment isolation and SQLite BEGIN IMMEDIATE writes."""

    def __init__(
        self,
        session_factory: sessionmaker[Session],
        environment: Environment,
        *,
        immediate: bool = False,
    ) -> None:
        self._session_factory = session_factory
        self.environment: Environment = environment
        self._immediate = immediate
        self._session: Session | None = None

    @property
    def session(self) -> Session:
        if self._session is None:
            raise RuntimeError("UnitOfWork session accessed outside context manager.")
        return self._session

    def __enter__(self) -> SqlAlchemyUnitOfWork:
        self._session = self._session_factory()
        if self._immediate and self._session.bind is not None and self._session.bind.dialect.name == "sqlite":
            # Explicitly open write transaction with BEGIN IMMEDIATE to prevent lock-upgrade deadlocks.
            self._session.connection().exec_driver_sql("BEGIN IMMEDIATE")
        self.accounts = SqlAlchemyAccountRepository(self._session, self.environment)
        self.orders = SqlAlchemyOrderRepository(self._session, self.environment)
        self.executions = SqlAlchemyExecutionRepository(self._session, self.environment)
        self.outbox = SqlAlchemyOutboxRepository(self._session, self.environment)
        self.audit_logs = SqlAlchemyAuditLogRepository(self._session, self.environment)
        return self

    def __exit__(self, exc_type: type[BaseException] | None, exc: BaseException | None, tb: Any) -> None:
        try:
            if exc_type is not None:
                self.rollback()
        finally:
            if self._session is not None:
                self._session.close()
                self._session = None

    def _verify_all_pending_objects_environment(self) -> None:
        for obj in list(self.session.new) + list(self.session.dirty):
            entity_env = getattr(obj, "environment", None)
            if entity_env is not None and entity_env != self.environment:
                raise EnvironmentIsolationError(
                    f"Blocked cross-environment commit: {type(obj).__name__}.environment={entity_env!r} != {self.environment!r}"
                )

    def commit(self) -> None:
        self._verify_all_pending_objects_environment()
        self.session.commit()

    def rollback(self) -> None:
        if self._session is not None:
            self._session.rollback()
