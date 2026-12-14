from pathlib import Path
from typing import Any

import pytest

from ims.application.health import HealthProbeResult, SystemHealthService
from ims.application.scheduler import BackgroundSchedulerService, DuplicateSchedulerError
from ims.presentation.ws import WebSocketHub


class _FakeSink:
    def __init__(self) -> None:
        self.messages: list[dict[str, Any]] = []

    def send_json_sync(self, payload: dict[str, Any]) -> None:
        self.messages.append(payload)


def test_system_health_isolates_degraded_and_failing_probes() -> None:
    health = SystemHealthService("mock")
    health.register_probe("db", lambda: HealthProbeResult("db", "HEALTHY", {"wal": True}))
    health.register_probe("broker", lambda: HealthProbeResult("broker", "DEGRADED", {"token": "secret123"}))
    res = health.evaluate()
    assert res["overall_status"] == "DEGRADED"
    assert res["components"]["broker"]["details"]["token"] == "[REDACTED]"

    health.register_probe("broken", lambda: (_ for _ in ()).throw(RuntimeError("boom api_key=abc")))
    res2 = health.evaluate()
    assert res2["overall_status"] == "UNHEALTHY"
    assert "abc" not in res2["components"]["broken"]["details"]["error"]


def test_scheduler_single_instance_lock_blocks_duplicate(tmp_path: Path) -> None:
    lock_file = tmp_path / "scheduler.lock"
    s1 = BackgroundSchedulerService(lock_file)
    s2 = BackgroundSchedulerService(lock_file)
    try:
        s1.register_interval_job("stale_check", lambda: None, seconds=60)
        s1.start()
        assert s1.is_running is True
        assert len(s1.list_jobs()) == 1

        with pytest.raises(DuplicateSchedulerError):
            s2.start()
    finally:
        s1.shutdown()

    # After s1 shuts down, s2 can cleanly acquire lock
    try:
        s2.start()
        assert s2.is_running is True
    finally:
        s2.shutdown()


def test_websocket_hub_subscription_and_quote_coalescing() -> None:
    hub = WebSocketHub()
    sink = _FakeSink()
    hub.register("c1", sink, {"quotes"})
    hub.buffer_quote("i2330", {"symbol": "2330", "last_price": "1000"})
    hub.buffer_quote("i2330", {"symbol": "2330", "last_price": "1005"})
    sent = hub.flush_quote_batch()
    assert sent == 1
    assert len(sink.messages) == 1
    assert sink.messages[0]["type"] == "quote.batch"
    assert len(sink.messages[0]["items"]) == 1
    assert sink.messages[0]["items"][0]["last_price"] == "1005"
