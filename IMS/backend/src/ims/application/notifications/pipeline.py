"""MOD-18 Part 2: Persistent Queue, Free Quota Manager (NT$0 Hard-Stop), Router, Retry & Delivery Tracker."""

from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from typing import Any
from uuid import uuid4

from sqlalchemy import select
from sqlalchemy.orm import Session

from ims.application.events import OutboxService
from ims.domain.models.core import NotificationMessage
from ims.domain.ports.adapters import NotificationAdapterPort
from ims.domain.ports.repositories import Environment
from ims.infrastructure.logging import SensitiveDataMasker
from ims.infrastructure.persistence.models import (
    AuditLogModel,
    NotificationChannelModel,
    NotificationQueueDeliveryModel,
    NotificationQuotaModel,
)

_RETRY_DELAYS_SEC = (15, 60, 300)


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _fmt_utc(dt: datetime) -> str:
    return dt.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")


class QuotaManager:
    """Enforces configurable free-tier limits (NT$0 hard-stop, never auto-pays)."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def get_active_quota(self, channel_id: str, now_str: str) -> NotificationQuotaModel | None:
        return self._session.execute(
            select(NotificationQuotaModel)
            .where(
                NotificationQuotaModel.channel_id == channel_id,
                NotificationQuotaModel.period_start_utc <= now_str,
                NotificationQuotaModel.period_end_utc >= now_str,
            )
            .limit(1)
        ).scalar_one_or_none()

    def has_free_quota(self, channel_id: str, now_str: str) -> tuple[bool, NotificationQuotaModel | None]:
        quota = self.get_active_quota(channel_id, now_str)
        if quota is None or quota.configured_limit is None:
            return True, quota
        return (quota.used_count < quota.configured_limit), quota

    def consume_if_available(self, channel_id: str, now_str: str) -> tuple[bool, NotificationQuotaModel | None]:
        ok, quota = self.has_free_quota(channel_id, now_str)
        if not ok:
            return False, quota
        if quota is not None:
            quota.used_count += 1
            quota.updated_at_utc = now_str
            self._session.flush()
        return True, quota

    def find_free_fallback_channel(
        self,
        *,
        exclude_channel_ids: set[str],
        now_str: str,
    ) -> NotificationChannelModel | None:
        candidates = list(
            self._session.execute(
                select(NotificationChannelModel)
                .where(
                    NotificationChannelModel.is_enabled == 1,
                    NotificationChannelModel.is_free_tier_only == 1,
                )
                .order_by(NotificationChannelModel.fallback_priority.asc())
            )
            .scalars()
            .all()
        )
        for ch in candidates:
            if ch.id in exclude_channel_ids:
                continue
            ok, _ = self.has_free_quota(ch.id, now_str)
            if ok:
                return ch
        return None


class NotificationPipelineService:
    """Persistent Notification Queue + Quota Guard + Free Fallback Router + Retry & Delivery Tracker."""

    def __init__(
        self,
        session: Session,
        environment: Environment,
        outbox: OutboxService,
        adapters: dict[str, NotificationAdapterPort],
    ) -> None:
        self._session = session
        self._env = environment
        self._outbox = outbox
        self._adapters = adapters
        self._quota = QuotaManager(session)

    def enqueue(
        self,
        *,
        dedup_key: str,
        channel_id: str,
        title: str,
        body: str,
        priority: str = "NORMAL",
        rule_id: str | None = None,
        source_event_id: str | None = None,
        is_privacy_masked: bool = False,
        fallback_from_delivery_id: str | None = None,
        max_attempts: int = 3,
        now: datetime | None = None,
    ) -> NotificationQueueDeliveryModel | None:
        existing = self._session.execute(
            select(NotificationQueueDeliveryModel.id).where(
                NotificationQueueDeliveryModel.environment == self._env,
                NotificationQueueDeliveryModel.dedup_key == dedup_key,
                NotificationQueueDeliveryModel.channel_id == channel_id,
            )
        ).scalar_one_or_none()
        if existing is not None:
            return None

        now_str = _fmt_utc(now or _utc_now())
        row = NotificationQueueDeliveryModel(
            id=str(uuid4()),
            environment=self._env,
            dedup_key=dedup_key,
            rule_id=rule_id,
            source_event_id=source_event_id,
            channel_id=channel_id,
            fallback_from_delivery_id=fallback_from_delivery_id,
            priority=priority,
            is_privacy_masked=1 if is_privacy_masked else 0,
            title=title,
            body=body,
            status="SCHEDULED",
            attempt_count=0,
            max_attempts=max_attempts,
            scheduled_at_utc=now_str,
            created_at_utc=now_str,
        )
        self._session.add(row)
        self._session.flush()
        return row

    def dispatch_due(self, *, now: datetime | None = None, limit: int = 50) -> dict[str, int]:
        now_dt = now or _utc_now()
        now_str = _fmt_utc(now_dt)

        rows = list(
            self._session.execute(
                select(NotificationQueueDeliveryModel)
                .where(
                    NotificationQueueDeliveryModel.environment == self._env,
                    NotificationQueueDeliveryModel.status == "SCHEDULED",
                )
                .order_by(NotificationQueueDeliveryModel.scheduled_at_utc.asc())
                .limit(limit)
            )
            .scalars()
            .all()
        )

        stats = {"sent": 0, "confirmed": 0, "retried": 0, "failed": 0, "suppressed_quota": 0, "fallbacks": 0}
        for row in rows:
            if row.next_retry_at_utc is not None and row.next_retry_at_utc > now_str:
                continue

            channel = self._session.get(NotificationChannelModel, row.channel_id)
            if channel is None or channel.is_enabled == 0:
                row.status = "FAILED"
                row.last_error_code = "CHANNEL_DISABLED"
                stats["failed"] += 1
                continue

            # Free-tier quota hard-stop check (NT$0 protection)
            allowed, quota = self._quota.consume_if_available(channel.id, now_str)
            if not allowed:
                row.status = "SUPPRESSED"
                row.suppression_reason = "QUOTA_EXHAUSTED"
                stats["suppressed_quota"] += 1
                self._session.add(
                    AuditLogModel(
                        environment=self._env,
                        actor_type="SYSTEM",
                        category="NOTIFICATION",
                        action="QUOTA_EXHAUSTED",
                        resource_type="notification_channel",
                        resource_id=channel.id,
                        result="BLOCKED",
                        details_masked_json=json.dumps({"channel_code": channel.channel_code, "delivery_id": row.id}),
                        occurred_at_utc=now_str,
                    )
                )
                if quota is not None and quota.exhausted_action == "FALLBACK":
                    fb = self._quota.find_free_fallback_channel(exclude_channel_ids={channel.id}, now_str=now_str)
                    if fb is not None:
                        fb_row = self.enqueue(
                            dedup_key=row.dedup_key,
                            channel_id=fb.id,
                            title=row.title,
                            body=row.body,
                            priority=row.priority,
                            rule_id=row.rule_id,
                            source_event_id=row.source_event_id,
                            is_privacy_masked=bool(row.is_privacy_masked),
                            fallback_from_delivery_id=row.id,
                            now=now_dt,
                        )
                        if fb_row is not None:
                            stats["fallbacks"] += 1
                self._session.flush()
                continue

            adapter = self._adapters.get(channel.channel_code)
            if adapter is None:
                row.status = "FAILED"
                row.last_error_code = "ADAPTER_NOT_REGISTERED"
                stats["failed"] += 1
                continue

            row.attempt_count += 1
            msg = NotificationMessage(
                delivery_id=row.id,
                environment=self._env,
                channel_code=channel.channel_code,
                title=row.title,
                body=row.body,
                priority=row.priority,  # type: ignore[arg-type]
                is_privacy_masked=bool(row.is_privacy_masked),
            )
            result = adapter.send(msg)
            if result.status in {"SENT", "DELIVERED_CONFIRMED"}:
                row.status = result.status
                row.external_message_id = result.external_message_id
                row.sent_at_utc = now_str
                if result.status == "DELIVERED_CONFIRMED":
                    row.confirmed_at_utc = now_str
                    stats["confirmed"] += 1
                else:
                    stats["sent"] += 1
                self._outbox.enqueue_in_tx(
                    self._session,
                    event_type="NotificationSent",
                    aggregate_key=row.id,
                    idempotency_key=f"ntf_sent:{row.id}",
                    source="MOD-18",
                    payload={"delivery_id": row.id, "channel": channel.channel_code, "status": row.status},
                )
            else:
                row.last_error_code = result.error_code
                row.last_error_message = (
                    SensitiveDataMasker.mask_text(result.error_message) if result.error_message else None
                )
                if result.retryable and row.attempt_count < row.max_attempts:
                    delay = _RETRY_DELAYS_SEC[min(row.attempt_count - 1, len(_RETRY_DELAYS_SEC) - 1)]
                    row.next_retry_at_utc = _fmt_utc(now_dt + timedelta(seconds=delay))
                    stats["retried"] += 1
                else:
                    row.status = "FAILED"
                    stats["failed"] += 1
                    self._outbox.enqueue_in_tx(
                        self._session,
                        event_type="NotificationFailed",
                        aggregate_key=row.id,
                        idempotency_key=f"ntf_fail:{row.id}",
                        source="MOD-18",
                        payload={"delivery_id": row.id, "channel": channel.channel_code, "error_code": row.last_error_code},
                    )
            self._session.flush()
        return stats
