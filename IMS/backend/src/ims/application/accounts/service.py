"""MOD-07 Account Management Service enforcing masking and environment isolation."""

from __future__ import annotations

from datetime import datetime, timezone
from uuid import uuid4

from sqlalchemy import select
from sqlalchemy.orm import Session

from ims.domain.ports.repositories import Environment, EnvironmentIsolationError
from ims.infrastructure.logging import mask_account_number
from ims.infrastructure.persistence.models import ApiSyncCheckpointModel, BrokerAccountModel


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


class AccountService:
    def __init__(self, session: Session, environment: Environment) -> None:
        self._session = session
        self._env = environment

    def create_account(
        self,
        *,
        broker_id: str,
        account_alias: str,
        account_type: str,
        base_currency: str,
        data_source_type: str,
        raw_account_no: str | None = None,
        secret_ref_key: str | None = None,
    ) -> BrokerAccountModel:
        if self._env == "prod" and (account_type == "MOCK" or data_source_type == "MOCK_API"):
            raise EnvironmentIsolationError("Production environment prohibits MOCK accounts.")
        now = _utc_now()
        acct = BrokerAccountModel(
            id=str(uuid4()),
            broker_id=broker_id,
            environment=self._env,
            account_alias=account_alias.strip(),
            masked_account_no=mask_account_number(raw_account_no) if raw_account_no else None,
            account_type=account_type,
            base_currency=base_currency.upper(),
            data_source_type=data_source_type,
            secret_ref_key=secret_ref_key,
            connection_status="DISCONNECTED",
            is_active=1,
            created_at_utc=now,
            updated_at_utc=now,
        )
        self._session.add(acct)
        self._session.flush()
        return acct

    def list_accounts(self, *, active_only: bool = True) -> list[BrokerAccountModel]:
        stmt = select(BrokerAccountModel).where(BrokerAccountModel.environment == self._env)
        if active_only:
            stmt = stmt.where(BrokerAccountModel.is_active == 1)
        return list(self._session.execute(stmt).scalars().all())

    def update_connection_status(self, account_id: str, status: str, *, synced: bool = False) -> BrokerAccountModel:
        acct = self._session.get(BrokerAccountModel, account_id)
        if acct is None or acct.environment != self._env:
            raise ValueError(f"Account not found: {account_id}")
        now = _utc_now()
        acct.connection_status = status
        if synced:
            acct.last_synced_at_utc = now
        acct.updated_at_utc = now
        self._session.flush()
        return acct

    def get_or_create_checkpoint(self, account_id: str, source: str, sync_scope: str) -> ApiSyncCheckpointModel:
        row = self._session.execute(
            select(ApiSyncCheckpointModel).where(
                ApiSyncCheckpointModel.environment == self._env,
                ApiSyncCheckpointModel.account_id == account_id,
                ApiSyncCheckpointModel.source == source,
                ApiSyncCheckpointModel.sync_scope == sync_scope,
            )
        ).scalar_one_or_none()
        if row is None:
            row = ApiSyncCheckpointModel(
                id=str(uuid4()),
                environment=self._env,
                account_id=account_id,
                source=source,
                sync_scope=sync_scope,
                last_status="NEVER",
                updated_at_utc=_utc_now(),
            )
            self._session.add(row)
            self._session.flush()
        return row
