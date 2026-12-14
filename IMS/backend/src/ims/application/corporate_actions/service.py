"""MOD-13 Corporate Actions Service (Splits, Reverse Splits & Stock Dividends)."""

from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal
from uuid import uuid4

from sqlalchemy import select
from sqlalchemy.orm import Session

from ims.domain.ports.repositories import Environment
from ims.domain.validation import validate_corporate_action
from ims.infrastructure.persistence.models import CorporateActionModel


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


class CorporateActionService:
    def __init__(self, session: Session, environment: Environment) -> None:
        self._session = session
        self._env = environment

    def register_action(
        self,
        *,
        instrument_id: str,
        market_code: str,
        symbol: str,
        action_type: str,
        effective_date: str,
        ratio_numerator: Decimal,
        ratio_denominator: Decimal,
        source: str = "MANUAL",
        notes: str | None = None,
    ) -> CorporateActionModel:
        validation = validate_corporate_action(
            {
                "environment": self._env,
                "market_code": market_code,
                "symbol": symbol,
                "action_type": action_type,
                "effective_date": effective_date,
                "ratio_numerator": ratio_numerator,
                "ratio_denominator": ratio_denominator,
                "source": source,
            }
        )
        if not validation.ok:
            raise ValueError("; ".join(i.message for i in validation.issues))

        model = CorporateActionModel(
            id=str(uuid4()),
            environment=self._env,
            instrument_id=instrument_id,
            action_type=action_type,
            effective_date=effective_date,
            ratio_numerator=ratio_numerator,
            ratio_denominator=ratio_denominator,
            status="APPLIED",
            source=source,
            notes=notes,
            created_at_utc=_utc_now(),
        )
        self._session.add(model)
        self._session.flush()
        return model

    def list_actions_for_instrument(self, instrument_id: str) -> list[CorporateActionModel]:
        stmt = (
            select(CorporateActionModel)
            .where(
                CorporateActionModel.environment == self._env,
                CorporateActionModel.instrument_id == instrument_id,
                CorporateActionModel.status == "APPLIED",
            )
            .order_by(CorporateActionModel.effective_date.asc())
        )
        return list(self._session.execute(stmt).scalars().all())
