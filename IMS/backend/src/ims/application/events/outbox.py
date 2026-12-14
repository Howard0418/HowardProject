"""MOD-05 SQLite Transactional Outbox Worker, Idempotent Consumer Ledger & Crash Recovery."""

from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Any, Callable
from uuid import uuid4

from sqlalchemy import select
from sqlalchemy.orm import Session

from ims.domain.ports.repositories import Environment
from ims.infrastructure.logging import SensitiveDataMasker
from ims.infrastructure.persistence.models import OutboxEventModel, OutboxProcessedConsumerModel

INTERNAL_EVENT_TYPES: frozenset[str] = frozenset(
    {
        "OrderUpdated",
        "ExecutionReceived",
        "ExecutionCorrected",
        "PositionUpdated",
        "QuoteReceived",
        "QuoteStale",
        "ProfitLossUpdated",
        "ThresholdCrossed",
        "NotificationRequested",
        "NotificationSent",
        "NotificationFailed",
        "ConnectionLost",
        "ConnectionRestored",
        "SyncCompleted",
        "SyncFailed",
    }
)


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _fmt_utc(dt: datetime) -> str:
    return dt.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")


@dataclass(frozen=True)
class OutboxEventEnvelope:
    event_id: str
    event_type: str
    environment: Environment
    aggregate_key: str
    idempotency_key: str
    source: str
    payload: dict[str, Any]
    occurred_at_utc: str
    correlation_id: str | None = None


EventHandler = Callable[[OutboxEventEnvelope], None]


class OutboxService:
    """Reliable SQLite Transactional Outbox dispatcher with crash recovery & idempotency."""

    def __init__(self, environment: Environment, *, lease_seconds: int = 30) -> None:
        self._env = environment
        self._lease_seconds = lease_seconds
        self._handlers: dict[str, list[tuple[str, EventHandler]]] = {}

    def register_handler(self, event_type: str, consumer_name: str, handler: EventHandler) -> None:
        if event_type not in INTERNAL_EVENT_TYPES:
            raise ValueError(f"Unknown internal event type: {event_type}")
        self._handlers.setdefault(event_type, []).append((consumer_name, handler))

    def enqueue_in_tx(
        self,
        session: Session,
        *,
        event_type: str,
        aggregate_key: str,
        idempotency_key: str,
        source: str,
        payload: dict[str, Any],
        occurred_at_utc: str | None = None,
        correlation_id: str | None = None,
        max_retries: int = 5,
    ) -> OutboxEventModel | None:
        """Persist event atomically inside caller's transaction; idempotently skips duplicates."""
        if event_type not in INTERNAL_EVENT_TYPES:
            raise ValueError(f"Unknown internal event type: {event_type}")

        existing = session.execute(
            select(OutboxEventModel.sequence_id).where(
                OutboxEventModel.environment == self._env,
                OutboxEventModel.idempotency_key == idempotency_key,
            )
        ).scalar_one_or_none()
        if existing is not None:
            return None

        now_str = _fmt_utc(_utc_now())
        safe_payload = SensitiveDataMasker.mask_value(payload)
        row = OutboxEventModel(
            event_id=str(uuid4()),
            environment=self._env,
            event_type=event_type,
            schema_version=1,
            aggregate_key=aggregate_key,
            idempotency_key=idempotency_key,
            source=source,
            correlation_id=correlation_id,
            payload_json=json.dumps(safe_payload, ensure_ascii=False),
            status="PENDING",
            retry_count=0,
            max_retries=max_retries,
            occurred_at_utc=occurred_at_utc or now_str,
            created_at_utc=now_str,
        )
        session.add(row)
        session.flush()
        return row

    def recover_inflight_events(self, session: Session, *, now: datetime | None = None) -> int:
        """Reclaim stale PROCESSING events whose lease expired (startup crash recovery)."""
        now_dt = now or _utc_now()
        now_str = _fmt_utc(now_dt)
        stale_rows = list(
            session.execute(
                select(OutboxEventModel).where(
                    OutboxEventModel.environment == self._env,
                    OutboxEventModel.status == "PROCESSING",
                    OutboxEventModel.locked_until_utc <= now_str,
                )
            )
            .scalars()
            .all()
        )
        for row in stale_rows:
            row.status = "RETRY_SCHEDULED"
            row.locked_until_utc = None
            row.next_retry_at_utc = now_str
        session.flush()
        return len(stale_rows)

    def dispatch_pending(self, session: Session, *, limit: int = 50, now: datetime | None = None) -> dict[str, int]:
        """Dispatch due PENDING / RETRY_SCHEDULED events in strict sequence_id order."""
        now_dt = now or _utc_now()
        now_str = _fmt_utc(now_dt)
        lease_until = _fmt_utc(now_dt + timedelta(seconds=self._lease_seconds))

        rows = list(
            session.execute(
                select(OutboxEventModel)
                .where(
                    OutboxEventModel.environment == self._env,
                    OutboxEventModel.status.in_(["PENDING", "RETRY_SCHEDULED"]),
                )
                .order_by(OutboxEventModel.sequence_id.asc())
                .limit(limit)
            )
            .scalars()
            .all()
        )

        stats = {"processed": 0, "retried": 0, "dead_letter": 0, "skipped_not_due": 0}
        for row in rows:
            if row.next_retry_at_utc is not None and row.next_retry_at_utc > now_str:
                stats["skipped_not_due"] += 1
                continue

            row.status = "PROCESSING"
            row.locked_until_utc = lease_until
            session.flush()

            envelope = OutboxEventEnvelope(
                event_id=row.event_id,
                event_type=row.event_type,
                environment=self._env,
                aggregate_key=row.aggregate_key,
                idempotency_key=row.idempotency_key,
                source=row.source,
                payload=json.loads(row.payload_json),
                occurred_at_utc=row.occurred_at_utc,
                correlation_id=row.correlation_id,
            )

            handlers = self._handlers.get(row.event_type, [])
            try:
                for consumer_name, handler in handlers:
                    already = session.get(OutboxProcessedConsumerModel, (consumer_name, row.event_id))
                    if already is not None:
                        continue
                    handler(envelope)
                    session.add(
                        OutboxProcessedConsumerModel(
                            consumer_name=consumer_name,
                            event_id=row.event_id,
                            processed_at_utc=now_str,
                        )
                    )
                    session.flush()
                row.status = "PROCESSED"
                row.locked_until_utc = None
                row.processed_at_utc = now_str
                stats["processed"] += 1
            except Exception as exc:  # noqa: BLE001
                row.retry_count += 1
                row.locked_until_utc = None
                row.last_error = SensitiveDataMasker.mask_text(str(exc))
                if row.retry_count >= row.max_retries:
                    row.status = "DEAD_LETTER"
                    stats["dead_letter"] += 1
                else:
                    backoff_sec = min(15 * (2 ** (row.retry_count - 1)), 300)
                    row.status = "RETRY_SCHEDULED"
                    row.next_retry_at_utc = _fmt_utc(now_dt + timedelta(seconds=backoff_sec))
                    stats["retried"] += 1
            session.flush()

        return stats
