import json
import logging

import httpx
import pytest

from ims.config import Settings, load_settings
from ims.infrastructure.logging import REDACTED, SensitiveDataMasker
from ims.infrastructure.logging.masker import MaskedJsonFormatter
from ims.main import ImsAppError, create_app


def test_settings_safe_defaults() -> None:
    cfg = load_settings()
    assert cfg.env == "mock"
    assert cfg.bind_host == "127.0.0.1"
    assert cfg.auto_trading_enabled is False
    assert cfg.real_broker_api_locked is True
    assert cfg.subscription_budget_twd == 0
    assert cfg.db_path.name == "ims_mock.db"

    prod_cfg = Settings(env="prod")
    assert prod_cfg.db_path.name == "ims_prod.db"
    assert prod_cfg.auto_trading_enabled is False


def test_sensitive_data_masker_redacts_all_secret_fields() -> None:
    sample = {
        "password": "my-secret-password",
        "api_key": "sk-123456789",
        "line_channel_token": "line-tok-abc",
        "smtp_pass": "mail-pass-xyz",
        "private_key": "-----BEGIN PRIVATE KEY-----",
        "account_no": "1234567890",
        "nested": {"authorization": "Bearer eyJhbGciOiJIUzI1NiJ9.abc.def", "safe": "2330"},
    }
    masked = SensitiveDataMasker.mask_value(sample)
    assert masked["password"] == REDACTED
    assert masked["api_key"] == REDACTED
    assert masked["line_channel_token"] == REDACTED
    assert masked["smtp_pass"] == REDACTED
    assert masked["private_key"] == REDACTED
    assert masked["account_no"] == "****7890"
    assert masked["nested"]["authorization"] == REDACTED
    assert masked["nested"]["safe"] == "2330"


def test_masked_json_formatter_redacts_inline_secrets() -> None:
    formatter = MaskedJsonFormatter()
    record = logging.LogRecord(
        name="ims.test",
        level=logging.INFO,
        pathname=__file__,
        lineno=1,
        msg="Auth failed Bearer superSecretToken123 https://user:pass@example.com api_key=abc999 account_no=987654321",
        args=(),
        exc_info=None,
    )
    record.context = {"cert_passphrase": "pfx-password", "symbol": "2330"}
    output = json.loads(formatter.format(record))
    assert "superSecretToken123" not in output["message"]
    assert "user:pass" not in output["message"]
    assert "abc999" not in output["message"]
    assert "987654321" not in output["message"]
    assert "****4321" in output["message"]
    assert output["context"]["cert_passphrase"] == REDACTED
    assert output["context"]["symbol"] == "2330"


@pytest.mark.asyncio
async def test_health_live_endpoint_and_security_headers() -> None:
    app = create_app(Settings(env="mock"))
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        resp = await client.get("/api/v1/health/live")
    assert resp.status_code == 200
    assert resp.json() == {"status": "ok"}
    assert resp.headers["X-IMS-Environment"] == "mock"
    assert resp.headers["X-Content-Type-Options"] == "nosniff"
    assert resp.headers["X-Frame-Options"] == "DENY"
    assert resp.headers["Referrer-Policy"] == "no-referrer"


@pytest.mark.asyncio
async def test_ims_app_error_masks_secrets() -> None:
    app = create_app(Settings(env="mock"))

    @app.get("/api/v1/_test_err")
    def trigger_err() -> None:
        raise ImsAppError(code="TEST_ERR", message="failed with token=topsecret999", status_code=400)

    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        resp = await client.get("/api/v1/_test_err")
    assert resp.status_code == 400
    body = resp.json()
    assert body["meta"]["environment"] == "mock"
    assert "topsecret999" not in body["error"]["message"]
    assert REDACTED in body["error"]["message"]
