"""IMS FastAPI Composition Root & Unified Error Handling."""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from ims import __version__
from ims.config import Settings, load_settings
from ims.infrastructure.logging import SensitiveDataMasker, configure_logging
from ims.presentation.api import register_api_routers
from ims.presentation.api.envelope import ImsAppError


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def create_app(settings: Settings | None = None) -> FastAPI:
    """Build and wire the FastAPI Modular Monolith application."""
    cfg = settings or load_settings()
    logger = configure_logging(cfg.log_level)

    app = FastAPI(
        title=cfg.app_name,
        version=__version__,
        docs_url="/api/docs" if cfg.env == "mock" else None,
        redoc_url=None,
    )
    app.state.settings = cfg
    app.state.logger = logger

    @app.middleware("http")
    async def security_headers_and_request_id(request: Request, call_next):  # type: ignore[no-untyped-def]
        request_id = str(uuid4())
        request.state.request_id = request_id
        response = await call_next(request)
        response.headers["X-Request-ID"] = request_id
        response.headers["X-IMS-Environment"] = cfg.env
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "no-referrer"
        return response

    @app.exception_handler(ImsAppError)
    async def handle_ims_error(request: Request, exc: ImsAppError) -> JSONResponse:
        request_id = getattr(request.state, "request_id", str(uuid4()))
        return JSONResponse(
            status_code=exc.status_code,
            content={
                "meta": {
                    "environment": cfg.env,
                    "request_id": request_id,
                    "timestamp_utc": _utc_now_iso(),
                },
                "error": {
                    "code": exc.code,
                    "message": SensitiveDataMasker.mask_text(exc.message),
                    "details": SensitiveDataMasker.mask_value(exc.details),
                },
            },
        )

    @app.exception_handler(RequestValidationError)
    async def handle_validation_error(request: Request, exc: RequestValidationError) -> JSONResponse:
        request_id = getattr(request.state, "request_id", str(uuid4()))
        return JSONResponse(
            status_code=422,
            content={
                "meta": {
                    "environment": cfg.env,
                    "request_id": request_id,
                    "timestamp_utc": _utc_now_iso(),
                },
                "error": {
                    "code": "VALIDATION_ERROR",
                    "message": "請求參數驗證失敗",
                    "details": SensitiveDataMasker.mask_value(exc.errors()),
                },
            },
        )

    @app.exception_handler(Exception)
    async def handle_unexpected_error(request: Request, exc: Exception) -> JSONResponse:
        request_id = getattr(request.state, "request_id", str(uuid4()))
        logger.error("Unhandled exception", exc_info=exc, extra={"context": {"request_id": request_id}})
        return JSONResponse(
            status_code=500,
            content={
                "meta": {
                    "environment": cfg.env,
                    "request_id": request_id,
                    "timestamp_utc": _utc_now_iso(),
                },
                "error": {
                    "code": "INTERNAL_ERROR",
                    "message": "系統發生未預期錯誤，請查看稽核紀錄",
                    "details": [],
                },
            },
        )

    register_api_routers(app, cfg)

    dist_dir = Path(__file__).resolve().parents[3] / "frontend" / "dist"
    assets_dir = dist_dir / "assets"
    if dist_dir.is_dir() and (dist_dir / "index.html").is_file():
        if assets_dir.is_dir():
            app.mount("/assets", StaticFiles(directory=str(assets_dir)), name="frontend-assets")

        @app.get("/", include_in_schema=False)
        def serve_spa_index() -> FileResponse:
            return FileResponse(dist_dir / "index.html")

        for _pwa_file in ("manifest.webmanifest", "sw.js", "icon.svg"):
            _file_path = dist_dir / _pwa_file
            if _file_path.is_file():

                def _make_handler(p: Path):
                    def _handler() -> FileResponse:
                        return FileResponse(p)

                    return _handler

                app.add_api_route(
                    f"/{_pwa_file}",
                    _make_handler(_file_path),
                    methods=["GET"],
                    include_in_schema=False,
                )

    return app


app = create_app()
