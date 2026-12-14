"""MOD-12 Transaction Management Service (Unified Immutable Ledger)."""

from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal
from uuid import uuid4

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ims.domain.ports.repositories import Environment
from ims.infrastructure.persistence.models import TransactionModel


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


class TransactionService:
    def __init__(self, session: Session, environment: Environment) -> None:
        self._session = session
        self._env = environment

    def record_transaction(
        self,
        *,
        account_id: str,
        instrument_id: str,
        tx_type: str,
        quantity_delta: Decimal,
        currency: str,
        trade_date: str,
        effective_at_utc: str,
        unit_price: Decimal | None = None,
        fee_amount: Decimal | None = None,
        fee_status: str = "UNKNOWN",
        tax_amount: Decimal | None = None,
        tax_status: str = "UNKNOWN",
        net_cash_amount: Decimal | None = None,
        execution_id: str | None = None,
        dividend_id: str | None = None,
        corporate_action_id: str | None = None,
        notes: str | None = None,
    ) -> TransactionModel:
        max_seq = self._session.execute(
            select(func.coalesce(func.max(TransactionModel.sequence_no), 0)).where(
                TransactionModel.environment == self._env,
                TransactionModel.account_id == account_id,
                TransactionModel.instrument_id == instrument_id,
            )
        ).scalar_one()

        tx = TransactionModel(
            id=str(uuid4()),
            environment=self._env,
            account_id=account_id,
            instrument_id=instrument_id,
            tx_type=tx_type,
            execution_id=execution_id,
            dividend_id=dividend_id,
            corporate_action_id=corporate_action_id,
            quantity_delta=quantity_delta,
            unit_price=unit_price,
            fee_amount=fee_amount,
            fee_status=fee_status,
            tax_amount=tax_amount,
            tax_status=tax_status,
            net_cash_amount=net_cash_amount,
            currency=currency,
            fx_rate_status="NOT_APPLICABLE" if currency == "TWD" else "UNKNOWN",
            trade_date=trade_date,
            effective_at_utc=effective_at_utc,
            sequence_no=int(max_seq) + 1,
            is_voided=0,
            notes=notes,
            created_at_utc=_utc_now(),
        )
        self._session.add(tx)
        self._session.flush()
        return tx

    def get_symbol_ledger(self, account_id: str, instrument_id: str) -> list[TransactionModel]:
        stmt = (
            select(TransactionModel)
            .where(
                TransactionModel.environment == self._env,
                TransactionModel.account_id == account_id,
                TransactionModel.instrument_id == instrument_id,
                TransactionModel.is_voided == 0,
            )
            .order_by(TransactionModel.effective_at_utc.asc(), TransactionModel.sequence_no.asc())
        )
        return list(self._session.execute(stmt).scalars().all())
