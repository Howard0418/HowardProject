from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

from ims.application.events import OutboxService
from ims.application.notifications import NotificationPipelineService
from ims.domain.models.core import DeliveryResult, NotificationMessage
from ims.infrastructure.persistence.database import Base, build_sqlite_engine, create_session_factory
from ims.infrastructure.persistence.models import (
    AuditLogModel,
    NotificationChannelModel,
    NotificationQueueDeliveryModel,
    NotificationQuotaModel,
)


class _MockChannelAdapter:
    def __init__(self, code: str, *, fail_first: int = 0) -> None:
        self.channel_code = code
        self._fail_first = fail_first
        self.calls: list[NotificationMessage] = []

    def supports_delivery_receipt(self) -> bool:
        return self.channel_code == "WEB_CENTER"

    def check_health(self) -> dict[str, Any]:
        return {"channel": self.channel_code, "ok": True}

    def send(self, message: NotificationMessage) -> DeliveryResult:
        self.calls.append(message)
        if len(self.calls) <= self._fail_first:
            return DeliveryResult(status="FAILED", error_code="HTTP_503", error_message="temporary", retryable=True)
        st = "DELIVERED_CONFIRMED" if self.supports_delivery_receipt() else "SENT"
        return DeliveryResult(status=st, external_message_id=f"{self.channel_code}-{len(self.calls)}")


def test_quota_hard_stop_free_fallback_dedup_and_retry(tmp_path: Path) -> None:
    engine = build_sqlite_engine(tmp_path / "ims_mock.db")
    try:
        Base.metadata.create_all(engine)
        sf = create_session_factory(engine)
        t0 = datetime(2026, 12, 3, 2, 0, 0, tzinfo=timezone.utc)
        t0_str = "2026-12-03T02:00:00.000000Z"

        outbox = OutboxService("mock")
        line_adapter = _MockChannelAdapter("LINE")
        tg_adapter = _MockChannelAdapter("TELEGRAM", fail_first=1)
        adapters = {"LINE": line_adapter, "TELEGRAM": tg_adapter}

        with sf() as session:
            session.add(
                NotificationChannelModel(
                    id="ch-line",
                    channel_code="LINE",
                    display_name="LINE Messaging API",
                    is_enabled=1,
                    is_free_tier_only=1,
                    fallback_priority=10,
                    updated_at_utc=t0_str,
                )
            )
            session.add(
                NotificationChannelModel(
                    id="ch-tg",
                    channel_code="TELEGRAM",
                    display_name="Telegram Bot",
                    is_enabled=1,
                    is_free_tier_only=1,
                    fallback_priority=20,
                    updated_at_utc=t0_str,
                )
            )
            session.flush()
            # Configure LINE monthly free limit = 1 for deterministic exhaustion test (AC-10)
            session.add(
                NotificationQuotaModel(
                    id="q-line",
                    channel_id="ch-line",
                    period_type="MONTHLY",
                    period_start_utc="2026-12-01T00:00:00.000000Z",
                    period_end_utc="2026-12-31T23:59:59.999999Z",
                    configured_limit=1,
                    used_count=0,
                    exhausted_action="FALLBACK",
                    updated_at_utc=t0_str,
                )
            )
            session.flush()

            svc = NotificationPipelineService(session, "mock", outbox, adapters)

            # Enqueue 1st message + duplicate (dedup blocks duplicate)
            m1 = svc.enqueue(dedup_key="BUY:EX1", channel_id="ch-line", title="[MOCK] Fill 1", body="body 1", now=t0)
            m1_dup = svc.enqueue(dedup_key="BUY:EX1", channel_id="ch-line", title="[MOCK] Fill 1", body="body 1", now=t0)
            assert m1 is not None and m1_dup is None

            # Enqueue 2nd message on LINE (will exceed limit=1!)
            m2 = svc.enqueue(dedup_key="BUY:EX2", channel_id="ch-line", title="[MOCK] Fill 2", body="body 2", now=t0)
            assert m2 is not None

            # Dispatch 1: m1 sent via LINE (uses 1/1), m2 suppressed by quota -> creates Telegram fallback!
            s1 = svc.dispatch_due(now=t0)
            assert s1["sent"] == 1
            assert s1["suppressed_quota"] == 1
            assert s1["fallbacks"] == 1
            assert len(line_adapter.calls) == 1  # ZERO paid overage calls!

            # Audit log recorded QUOTA_EXHAUSTED
            audits = [a.action for a in session.query(AuditLogModel).all()]
            assert "QUOTA_EXHAUSTED" in audits

            # Dispatch 2: fallback row on Telegram fails once (retryable) -> schedules retry
            s2 = svc.dispatch_due(now=t0)
            assert s2["retried"] == 1

            # Dispatch 3 (after 15s backoff): fallback row succeeds on Telegram!
            s3 = svc.dispatch_due(now=t0 + timedelta(seconds=20))
            assert s3["sent"] == 1
            assert len(tg_adapter.calls) == 2

            # Verify m2 original row is SUPPRESSED and fallback row is SENT
            session.refresh(m2)
            assert m2.status == "SUPPRESSED" and m2.suppression_reason == "QUOTA_EXHAUSTED"
            fb_rows = session.query(NotificationQueueDeliveryModel).filter_by(fallback_from_delivery_id=m2.id).all()
            assert len(fb_rows) == 1 and fb_rows[0].status == "SENT"
            session.commit()
    finally:
        engine.dispose()
