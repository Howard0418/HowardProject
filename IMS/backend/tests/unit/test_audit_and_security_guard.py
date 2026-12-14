"""MOD-03 Audit Log & Automated Static/Runtime Security Guard Tests (SEC-CHK-01 .. SEC-CHK-06)."""

from __future__ import annotations

import ast
from pathlib import Path
from types import SimpleNamespace

import pytest
from fastapi.routing import APIRoute
from sqlalchemy.exc import IntegrityError

from ims.application.audit import AuditLogService
from ims.config import load_settings
from ims.infrastructure.persistence.database import Base, build_sqlite_engine, create_session_factory
from ims.infrastructure.persistence.models.system import BackupRecordModel
from ims.main import create_app
from ims.presentation.api.envelope import ImsAppError, require_csrf, require_session

REPO_ROOT = Path(__file__).resolve().parents[3]
BACKEND_SRC = REPO_ROOT / "backend" / "src" / "ims"

FORBIDDEN_TRADING_FUNC_NAMES: frozenset[str] = frozenset(
    {
        "place_order",
        "submit_order",
        "create_order",
        "modify_order",
        "update_order",
        "cancel_order",
        "delete_order",
        "send_order",
        "execute_trade",
    }
)


def _iter_api_routes(app) -> list[APIRoute]:
    collected: list[APIRoute] = []

    def _walk(routes) -> None:
        for r in routes:
            if isinstance(r, APIRoute):
                collected.append(r)
            elif hasattr(r, "original_router") and hasattr(r.original_router, "routes"):
                _walk(r.original_router.routes)
            elif hasattr(r, "routes"):
                _walk(r.routes)

    _walk(app.routes)
    return collected


def test_sec_chk_01_zero_trading_methods_and_endpoints() -> None:
    """SEC-CHK-01: AST scan & route scan confirm ZERO order placement/modify/cancel operations."""
    violations: list[str] = []
    for py_file in BACKEND_SRC.rglob("*.py"):
        tree = ast.parse(py_file.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                if node.name.lower() in FORBIDDEN_TRADING_FUNC_NAMES:
                    violations.append(f"{py_file.name}:{node.name}")
    assert not violations, f"Forbidden trading methods detected: {violations}"

    app = create_app(load_settings(env="mock"))
    paths = app.openapi()["paths"]
    for path, ops in paths.items():
        if "/orders" in path:
            write_ops = set(ops.keys()) - {"get"}
            assert not write_ops, f"Forbidden write endpoint on orders: {path} {write_ops}"


def test_sec_chk_02_gitignore_and_no_hardcoded_secrets() -> None:
    """SEC-CHK-02: .gitignore blocks .env, DB files, certs & keys; no real credentials in repo."""
    gitignore = (REPO_ROOT / ".gitignore").read_text(encoding="utf-8")
    for pattern in (".env", "*.db", "*.sqlite", "*.pfx", "*.p12", "*.pem", "*.key"):
        assert pattern in gitignore, f"Missing required .gitignore pattern: {pattern}"

    forbidden_literals = ("-----BEGIN PRIVATE KEY-----", "-----BEGIN RSA PRIVATE KEY-----")
    for src_dir in (BACKEND_SRC, REPO_ROOT / "frontend" / "src"):
        for path in src_dir.rglob("*"):
            if path.is_file() and path.suffix in {".py", ".ts", ".tsx"}:
                content = path.read_text(encoding="utf-8")
                for marker in forbidden_literals:
                    assert marker not in content, f"Hardcoded secret marker in {path}"


def test_sec_chk_03_audit_log_append_only_and_mandatory_secret_masking(tmp_path: Path) -> None:
    """SEC-CHK-03: All sensitive fields injected into AuditLogService are masked before DB write."""
    engine = build_sqlite_engine(tmp_path / "audit_sec.db")
    Base.metadata.create_all(engine)
    db = create_session_factory(engine)()
    audit = AuditLogService(db, environment="mock")

    # Verify append-only: no update/delete methods exist on AuditLogService
    assert not hasattr(audit, "delete")
    assert not hasattr(audit, "update")

    audit.record(
        category="CONFIG",
        action="CHANNEL_SECRET_UPDATED",
        result="SUCCESS",
        actor_type="USER",
        details={
            "password": "MySecretPassword123!",
            "api_key": "sk-live-secret-9999",
            "token": "line-token-abc",
            "authorization": "Bearer top-secret-jwt-value",
            "proxy_url": "https://trader:pass123@broker.example.com",
            "account_no": "123456789012",
        },
    )
    db.commit()

    rows = audit.query(category="CONFIG")
    assert len(rows) == 1
    stored = rows[0].details_masked_json
    for leaked in ("MySecretPassword123!", "sk-live-secret-9999", "line-token-abc", "top-secret-jwt-value", "pass123", "123456789012"):
        assert leaked not in stored, f"Unmasked secret leaked into audit_logs: {leaked}"
    assert "[REDACTED]" in stored
    assert "****9012" in stored


def test_sec_chk_04_all_protected_endpoints_enforce_auth() -> None:
    """SEC-CHK-04: Every API route outside the strict public allowlist requires session/CSRF auth."""
    public_allowlist = {
        "/api/v1/health/live",
        "/api/v1/auth/status",
        "/api/v1/auth/setup",
        "/api/v1/auth/login",
    }
    app = create_app(load_settings(env="mock"))
    api_routes = [r for r in _iter_api_routes(app) if r.path.startswith("/api/v1/")]
    assert len(api_routes) >= 45

    unprotected: list[str] = []
    for route in api_routes:
        if route.path in public_allowlist:
            continue
        dep_calls = {d.call for d in route.dependant.dependencies}
        if require_session not in dep_calls and require_csrf not in dep_calls:
            unprotected.append(f"{sorted(route.methods)} {route.path}")
    assert not unprotected, f"Unprotected API endpoints detected: {unprotected}"

    # Verify require_session raises 401 on unauthenticated request object
    fake_req = SimpleNamespace(cookies={}, app=app)
    with pytest.raises(ImsAppError) as err:
        require_session(fake_req)  # type: ignore[arg-type]
    assert err.value.status_code == 401


def test_sec_chk_05_backup_schema_forbids_secrets(tmp_path: Path) -> None:
    """SEC-CHK-05: Database CHECK constraint blocks recording any backup with contains_secrets=1."""
    engine = build_sqlite_engine(tmp_path / "bkp_chk.db")
    Base.metadata.create_all(engine)
    db = create_session_factory(engine)()

    db.add(
        BackupRecordModel(
            id="bkp-illegal",
            environment="mock",
            operation_type="BACKUP",
            trigger_mode="MANUAL",
            file_name="bad.db",
            schema_revision="39233e60b391",
            contains_secrets=1,
            status="COMPLETED",
            started_at_utc="2026-12-03T08:00:00Z",
        )
    )
    with pytest.raises(IntegrityError):
        db.commit()
    db.rollback()


def test_sec_chk_06_prod_environment_excludes_all_mock_routes() -> None:
    """SEC-CHK-06: IMS_ENV=prod completely unmounts /api/v1/mock/simulate/* and swagger docs."""
    prod_app = create_app(load_settings(env="prod"))
    prod_paths = prod_app.openapi()["paths"]
    assert not any("/mock/simulate" in p for p in prod_paths)
    assert prod_app.docs_url is None
    assert prod_app.state.runtime.accounts == []
    assert prod_app.state.runtime.quotes == {}
