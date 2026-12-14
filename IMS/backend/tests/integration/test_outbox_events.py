from datetime import datetime, timedelta, timezone
from pathlib import Path

from ims.application.events import OutboxEventEnvelope, OutboxService
from ims.infrastructure.persistence.database import Base, build_sqlite_engine, create_session_factory
from ims.infrastructure.persistence.models import OutboxEventModel


def test_outbox_idempotency_crash_recovery_and_dead_letter(tmp_path: Path) -> None:
    engine = build_sqlite_engine(tmp_path / "ims_mock.db")
    try:
        Base.metadata.create_all(engine)
        sf = create_session_factory(engine)
        outbox = OutboxService("mock", lease_seconds=10)

        received: list[str] = []
        outbox.register_handler("ExecutionReceived", "MOD-15_PORTFOLIO", lambda e: received.append(e.event_id))

        with sf() as s:
            ev1 = outbox.enqueue_in_tx(
                s,
                event_type="ExecutionReceived",
                aggregate_key="a1:2330",
                idempotency_key="exec:a1:E1",
                source="MOD-10",
                payload={"symbol": "2330", "secret_token": "should-mask"},
            )
            dup = outbox.enqueue_in_tx(
                s,
                event_type="ExecutionReceived",
                aggregate_key="a1:2330",
                idempotency_key="exec:a1:E1",
                source="MOD-10",
                payload={"symbol": "2330"},
            )
            assert ev1 is not None and dup is None
            assert "should-mask" not in ev1.payload_json
            s.commit()

        # Simulate crash mid-processing: mark PROCESSING with expired lease
        t0 = datetime(2026, 12, 3, 7, 0, 0, tzinfo=timezone.utc)
        with sf() as s:
            row = s.query(OutboxEventModel).first()
            assert row is not None
            row.status = "PROCESSING"
            row.locked_until_utc = "2026-12-03T06:59:00Z"
            s.commit()

        # Startup recovery reclaims stale event and dispatches cleanly once
        with sf() as s:
            reclaimed = outbox.recover_inflight_events(s, now=t0)
            assert reclaimed == 1
            stats = outbox.dispatch_pending(s, now=t0)
            assert stats["processed"] == 1
            s.commit()
        assert len(received) == 1

        # Re-running consumer on same event_id is idempotent (skipped)
        with sf() as s:
            row = s.query(OutboxEventModel).first()
            assert row is not None
            row.status = "PENDING"
            s.commit()
        with sf() as s:
            outbox.dispatch_pending(s, now=t0)
            s.commit()
        assert len(received) == 1

        # Failing handler moves to RETRY_SCHEDULED then DEAD_LETTER after max_retries=2
        def always_fail(_e: OutboxEventEnvelope) -> None:
            raise RuntimeError("transient error")

        outbox.register_handler("SyncFailed", "MOD-18_NOTIFY", always_fail)
        with sf() as s:
            outbox.enqueue_in_tx(
                s,
                event_type="SyncFailed",
                aggregate_key="a1",
                idempotency_key="syncfail:1",
                source="MOD-08",
                payload={"reason": "timeout"},
                max_retries=2,
            )
            s.commit()

        with sf() as s:
            st1 = outbox.dispatch_pending(s, now=t0)
            assert st1["retried"] == 1
            st2 = outbox.dispatch_pending(s, now=t0 + timedelta(seconds=60))
            assert st2["dead_letter"] == 1
            s.commit()
    finally:
        engine.dispose()
