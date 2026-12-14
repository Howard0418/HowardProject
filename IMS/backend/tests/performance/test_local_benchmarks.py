"""Local Internal Performance Benchmarks for AC-01 (<=3s), AC-02 (<=1s) & Memory Bound (TASK-046).

DISCLAIMER: These benchmarks measure internal local IMS processing latency in Mock mode only.
They do NOT guarantee external broker/market-data API network latency.
"""

from __future__ import annotations

import time
from decimal import Decimal
from types import SimpleNamespace

from ims.config import load_settings
from ims.infrastructure.cache.quote_cache import BoundedQuoteCache
from ims.main import create_app
from ims.presentation.api.auth import AuthCredentials, auth_setup
from ims.presentation.api.dashboard import dashboard_summary
from ims.presentation.api.mock_sim import SimExecutionPayload, SimQuotePayload, simulate_execution, simulate_quote


class _DummyResp:
    def set_cookie(self, *_args: object, **_kwargs: object) -> None:
        return None


def _percentile(values: list[float], pct: float) -> float:
    ordered = sorted(values)
    idx = min(len(ordered) - 1, max(0, int(len(ordered) * pct / 100.0)))
    return ordered[idx]


def test_perf_ac01_execution_internal_latency_under_3s() -> None:
    """AC-01 internal benchmark: execution ingest + notification enqueue <= 3000 ms (p99)."""
    app = create_app(load_settings(env="mock"))
    req = SimpleNamespace(app=app, state=SimpleNamespace(request_id="perf-ac01"), cookies={})
    auth_setup(AuthCredentials(username="owner", password="StrongImsPass!2026"), req, _DummyResp())  # type: ignore[arg-type]
    session = next(iter(app.state.runtime.sessions.values()))

    latencies_ms: list[float] = []
    for i in range(50):
        t0 = time.perf_counter()
        simulate_execution(
            SimExecutionPayload(
                instrument_id="inst-tw-2330",
                symbol="2330",
                name="台積電",
                side="BUY",
                quantity="10",
                price=f"{Decimal('1060.00') + Decimal(i) * Decimal('0.50')}",
            ),
            req,  # type: ignore[arg-type]
            session,
        )
        latencies_ms.append((time.perf_counter() - t0) * 1000.0)

    p50 = _percentile(latencies_ms, 50)
    p95 = _percentile(latencies_ms, 95)
    p99 = _percentile(latencies_ms, 99)
    print(f"[BENCH AC-01 LOCAL INTERNAL] n=50 p50={p50:.3f}ms p95={p95:.3f}ms p99={p99:.3f}ms")
    assert p99 < 3000.0


def test_perf_ac02_quote_pnl_recalc_under_1s_and_bounded_cache() -> None:
    """AC-02 internal benchmark: valid quote update + portfolio P&L refresh <= 1000 ms (p99)."""
    app = create_app(load_settings(env="mock"))
    req = SimpleNamespace(app=app, state=SimpleNamespace(request_id="perf-ac02"), cookies={})
    auth_setup(AuthCredentials(username="owner", password="StrongImsPass!2026"), req, _DummyResp())  # type: ignore[arg-type]
    session = next(iter(app.state.runtime.sessions.values()))

    latencies_ms: list[float] = []
    for i in range(50):
        t0 = time.perf_counter()
        simulate_quote(
            SimQuotePayload(
                instrument_id="inst-tw-2330",
                last_price=f"{Decimal('1065.00') + Decimal(i) * Decimal('0.50')}",
                is_stale=False,
                freshness_status="REALTIME_MOCK",
            ),
            req,  # type: ignore[arg-type]
            session,
        )
        dashboard_summary(req, cost_method="WEIGHTED_AVG", _session=session)  # type: ignore[arg-type]
        latencies_ms.append((time.perf_counter() - t0) * 1000.0)

    p50 = _percentile(latencies_ms, 50)
    p95 = _percentile(latencies_ms, 95)
    p99 = _percentile(latencies_ms, 99)
    print(f"[BENCH AC-02 LOCAL INTERNAL] n=50 p50={p50:.3f}ms p95={p95:.3f}ms p99={p99:.3f}ms")
    assert p99 < 1000.0

    # Memory stability check: bounded quote cache never exceeds max_entries under burst load
    cache = BoundedQuoteCache(max_entries=100)
    for i in range(500):
        cache.put(f"inst-{i}", SimpleNamespace(last_price=Decimal("100.00")))  # type: ignore[arg-type]
    assert cache.size() <= 100
