"""MOD-03 Append-Only Audit Log Service with mandatory SensitiveDataMasker enforcement."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from ims.infrastructure.logging.masker import SensitiveDataMasker
from ims.infrastructure.persistence.models.system import AuditLogModel

VALID_AUDIT_CATEGORIES: frozenset[str] = frozenset(
    {"AUTH", "CONFIG", "SYNC", "IMPORT", "RECONCILE", "NOTIFICATION", "BACKUP", "SECURITY"}
)


class AuditLogService:
    """Append-only Audit Log writer & paginated reader (no update/delete operations permitted)."""

    def __init__(self, session: Session, environment: str = "mock") -> None:
        if environment not in {"mock", "prod"}:
            raise ValueError(f"Unsupported environment: {environment}")
        self._db = session
        self._env = environment

    def record(
        self,
        *,
        category: str,
        action: str,
        result: str,
        actor_type: str = "SYSTEM",
        actor_user_id: str | None = None,
        resource_type: str | None = None,
        resource_id: str | None = None,
        details: dict[str, Any] | None = None,
        occurred_at_utc: str | None = None,
    ) -> AuditLogModel:
        if category not in VALID_AUDIT_CATEGORIES:
            raise ValueError(f"Invalid audit category: {category}")
        masked_details = SensitiveDataMasker.mask_value(details or {})
        row = AuditLogModel(
            environment=self._env,
            actor_type=actor_type,
            actor_user_id=actor_user_id,
            category=category,
            action=action,
            resource_type=resource_type,
            resource_id=resource_id,
            result=result,
            details_masked_json=json.dumps(masked_details, ensure_ascii=False),
            occurred_at_utc=occurred_at_utc
            or datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
        )
        self._db.add(row)
        self._db.flush()
        return row

    def query(
        self,
        *,
        category: str | None = None,
        action: str | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> list[AuditLogModel]:
        stmt = select(AuditLogModel).where(AuditLogModel.environment == self._env)
        if category:
            stmt = stmt.where(AuditLogModel.category == category)
        if action:
            stmt = stmt.where(AuditLogModel.action == action)
        stmt = stmt.order_by(desc(AuditLogModel.id)).offset(max(0, offset)).limit(max(1, min(limit, 500)))
        return list(self._db.execute(stmt).scalars().all())
