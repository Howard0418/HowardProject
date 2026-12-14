"""MOD-14 Dividend Management Service (Estimated vs Actual Paid + DRIP + Annual Summary)."""

from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal
from uuid import uuid4

from sqlalchemy import select
from sqlalchemy.orm import Session

from ims.application.transactions.service import TransactionService
from ims.domain.ports.repositories import Environment
from ims.infrastructure.persistence.models import DividendModel, TransactionModel


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


class DividendService:
    def __init__(self, session: Session, environment: Environment) -> None:
        self._session = session
        self._env = environment
        self._tx_service = TransactionService(session, environment)

    def schedule_dividend(
        self,
        *,
        account_id: str,
        instrument_id: str,
        ex_dividend_date: str,
        currency: str,
        payment_date: str | None = None,
        eligible_quantity: Decimal | None = None,
        cash_per_share: Decimal | None = None,
        dividend_type: str = "CASH",
        source: str = "MANUAL",
    ) -> DividendModel:
        now = _utc_now()
        est_gross = (
            eligible_quantity * cash_per_share
            if (eligible_quantity is not None and cash_per_share is not None)
            else None
        )
        div = DividendModel(
            id=str(uuid4()),
            environment=self._env,
            account_id=account_id,
            instrument_id=instrument_id,
            dividend_type=dividend_type,
            ex_dividend_date=ex_dividend_date,
            payment_date=payment_date,
            eligible_quantity=eligible_quantity,
            cash_per_share=cash_per_share,
            estimated_gross_amount=est_gross,
            currency=currency,
            is_reinvested=0,
            status="ESTIMATED",
            source=source,
            created_at_utc=now,
            updated_at_utc=now,
        )
        self._session.add(div)
        self._session.flush()
        return div

    def confirm_payout(
        self,
        dividend_id: str,
        *,
        actual_gross_amount: Decimal,
        withholding_tax: Decimal | None = None,
        actual_net_amount: Decimal | None = None,
        payment_date: str | None = None,
    ) -> DividendModel:
        div = self._session.get(DividendModel, dividend_id)
        if div is None or div.environment != self._env:
            raise ValueError(f"Dividend not found: {dividend_id}")
        div.actual_gross_amount = actual_gross_amount
        div.withholding_tax = withholding_tax
        if actual_net_amount is not None:
            div.actual_net_amount = actual_net_amount
        elif withholding_tax is not None:
            div.actual_net_amount = actual_gross_amount - withholding_tax
        else:
            div.actual_net_amount = actual_gross_amount
        if payment_date is not None:
            div.payment_date = payment_date
        div.status = "PAID"
        div.updated_at_utc = _utc_now()
        self._session.flush()
        return div

    def record_drip_reinvestment(
        self,
        dividend_id: str,
        *,
        reinvested_quantity: Decimal,
        reinvested_unit_price: Decimal,
        fee_amount: Decimal = Decimal("0"),
        trade_date: str,
        effective_at_utc: str,
    ) -> TransactionModel:
        div = self._session.get(DividendModel, dividend_id)
        if div is None or div.environment != self._env:
            raise ValueError(f"Dividend not found: {dividend_id}")
        if div.status != "PAID":
            raise ValueError("DRIP requires dividend status == PAID.")
        div.is_reinvested = 1
        div.updated_at_utc = _utc_now()
        return self._tx_service.record_transaction(
            account_id=div.account_id,
            instrument_id=div.instrument_id,
            tx_type="DRIP",
            quantity_delta=reinvested_quantity,
            unit_price=reinvested_unit_price,
            fee_amount=fee_amount,
            fee_status="ACTUAL",
            tax_amount=Decimal("0"),
            tax_status="ACTUAL",
            currency=div.currency,
            trade_date=trade_date,
            effective_at_utc=effective_at_utc,
            dividend_id=div.id,
            notes="股息再投入 (DRIP)",
        )

    def get_annual_paid_summary(self, account_id: str | None = None) -> dict[str, dict[str, Decimal]]:
        """Aggregate ONLY PAID actual_net_amount grouped by year -> currency (strictly excludes ESTIMATED)."""
        stmt = select(DividendModel).where(
            DividendModel.environment == self._env,
            DividendModel.status == "PAID",
        )
        if account_id is not None:
            stmt = stmt.where(DividendModel.account_id == account_id)
        rows = list(self._session.execute(stmt).scalars().all())
        summary: dict[str, dict[str, Decimal]] = {}
        for row in rows:
            if row.actual_net_amount is None:
                continue
            year = (row.payment_date or row.ex_dividend_date)[:4]
            summary.setdefault(year, {})
            summary[year][row.currency] = summary[year].get(row.currency, Decimal("0")) + row.actual_net_amount
        return summary
