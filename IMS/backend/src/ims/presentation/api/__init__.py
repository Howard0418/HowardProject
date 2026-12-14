"""REST & WebSocket router registration for IMS presentation layer."""

from __future__ import annotations

from fastapi import FastAPI

from ims.config import Settings
from ims.presentation.api.auth import router as auth_router
from ims.presentation.api.dashboard import router as dashboard_router
from ims.presentation.api.health import router as health_router
from ims.presentation.api.mock_sim import router as mock_sim_router
from ims.presentation.api.notifications import router as notifications_router
from ims.presentation.api.portfolio import router as portfolio_router
from ims.presentation.api.state import build_runtime_state
from ims.presentation.api.system import router as system_router
from ims.presentation.api.taishin import attach_taishin_adapters, router as taishin_router
from ims.presentation.api.trading import router as trading_router


def register_api_routers(app: FastAPI, cfg: Settings) -> None:
    """Attach runtime state and mount all IMS API routers (mock_sim ONLY in mock env)."""
    app.state.runtime = build_runtime_state(cfg)
    app.include_router(health_router)
    app.include_router(auth_router)
    app.include_router(dashboard_router)
    app.include_router(trading_router)
    app.include_router(portfolio_router)
    app.include_router(notifications_router)
    app.include_router(system_router)
    app.include_router(taishin_router)
    attach_taishin_adapters(app)
    if cfg.env == "mock":
        app.include_router(mock_sim_router)
