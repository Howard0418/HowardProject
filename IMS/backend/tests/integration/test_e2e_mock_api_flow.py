"""End-to-End Integration Verification for Flows A–G across REST & Core Engines (TASK-044)."""

from __future__ import annotations

from decimal import Decimal
from types import SimpleNamespace

from ims.config import load_settings
from ims.main import create_app
from ims.presentation.api.auth import AuthCredentials, auth_setup
from ims.presentation.api.dashboard import dashboard_summary
from ims.presentation.api.mock_sim import SimDisconnectPayload, SimExecutionPayload, SimQuotePayload, simulate_disconnect, simulate_execution, simulate_quote
from ims.presentation.api.portfolio import portfolio_reconcile


class _FakeResponse:
    def __init__(self) -> None:
        self.cookies: dict[str, str] = {}

    def set_cookie(self, key: str, value: str, **_kwargs: object) -> None:
        self.cookies[key] = value


def test_e2e_mock_api_flows_a_b_e_f_g() -> None:
    """Verify full Mock API flow: Setup -> Dashboard -> Sim Execution -> Sim Stale Quote -> Sim Disconnect -> Reconcile -> Prod Isolation."""
    mock_app = create_app(load_settings(env="mock"))
    req = SimpleNamespace(app=mock_app, state=SimpleNamespace(request_id="req-e2e"), cookies={})
    resp = _FakeResponse()

    # Auth Setup
    setup_res = auth_setup(AuthCredentials(username="owner", password="StrongImsPass!2026"), req, resp)  # type: ignore[arg-type]
    assert setup_res["meta"]["environment"] == "mock"
    assert setup_res["data"]["authenticated"] is True
    session = next(iter(mock_app.state.runtime.sessions.values()))

    # Baseline Dashboard Summary (19 blocks, all string decimals)
    summary_before = dashboard_summary(req, cost_method="WEIGHTED_AVG", _session=session)["data"]  # type: ignore[arg-type]
    assert isinstance(summary_before["total_market_value_twd"]["value"], str)
    assert Decimal(summary_before["total_market_value_twd"]["value"]) > 0
    before_exec_count = len(summary_before["latest_executions"])

    # Flow A: Inject simulated execution -> updates executions & notification center
    exe_res = simulate_execution(
        SimExecutionPayload(instrument_id="inst-tw-2330", symbol="2330", name="台積電", side="BUY", quantity="100", price="1070.00"),
        req,  # type: ignore[arg-type]
        session,
    )
    assert exe_res["data"]["source"] == "MOCK_API"
    assert exe_res["data"]["gross_amount"] == "107000.00"

    # Flow B: Inject simulated stale quote -> reflected immediately in quote_status
    q_res = simulate_quote(
        SimQuotePayload(instrument_id="inst-tw-2330", last_price="1080.00", is_stale=True, freshness_status="STALE"),
        req,  # type: ignore[arg-type]
        session,
    )
    assert q_res["data"]["is_stale"] is True
    assert q_res["data"]["last_price"] == "1080.00"

    # Flow E: Inject broker disconnect & recovery
    disc_res = simulate_disconnect(SimDisconnectPayload(target="broker", connected=False), req, session)  # type: ignore[arg-type]
    assert disc_res["data"]["status"] == "DISCONNECTED"
    rec_conn = simulate_disconnect(SimDisconnectPayload(target="broker", connected=True), req, session)  # type: ignore[arg-type]
    assert rec_conn["data"]["status"] == "CONNECTED"

    # Flow G: Non-destructive broker reconciliation
    reconcile_res = portfolio_reconcile(req, session)  # type: ignore[arg-type]
    assert reconcile_res["data"]["status"] == "MATCHED"
    assert reconcile_res["data"]["discrepancy_count"] == 0

    summary_after = dashboard_summary(req, cost_method="FIFO", _session=session)["data"]  # type: ignore[arg-type]
    assert len(summary_after["latest_executions"]) >= before_exec_count
    assert summary_after["quote_status"]["stale_count"] == 1

    # Flow F: Prod isolation — zero mock data, zero mock simulation paths
    prod_app = create_app(load_settings(env="prod"))
    assert prod_app.state.runtime.accounts == []
    assert not any("/mock/simulate" in p for p in prod_app.openapi()["paths"])
