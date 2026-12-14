"""Sensitive data masking & structured JSON logging per docs/security.md."""

from __future__ import annotations

import json
import logging
import re
from datetime import datetime, timezone
from typing import Any

REDACTED = "[REDACTED]"

SENSITIVE_KEY_TOKENS: tuple[str, ...] = (
    "password",
    "passwd",
    "secret",
    "token",
    "access_token",
    "refresh_token",
    "api_key",
    "apikey",
    "authorization",
    "cookie",
    "set-cookie",
    "private_key",
    "cert",
    "certificate",
    "pfx",
    "passphrase",
    "pin",
    "otp",
    "smtp_pass",
)

_BEARER_RE = re.compile(r"(?i)\bBearer\s+[A-Za-z0-9\-._~+/]+=*")
_URL_CRED_RE = re.compile(r"(https?://)([^/\s:@]+):([^/\s@]+)@")
_KV_SECRET_RE = re.compile(
    r"(?i)\b(password|passwd|secret|token|api_key|apikey|passphrase|pin|otp|smtp_pass)\s*([=:])\s*([^\s,;\"']+)"
)
_ACCOUNT_NO_RE = re.compile(r"(?i)(account[_\s-]?no|acct[_\s-]?no)\s*([=:])\s*(\d{7,})")


def mask_account_number(account_no: str) -> str:
    """Keep only the last 4 digits of a broker account number."""
    digits = account_no.strip()
    if len(digits) <= 4:
        return "****"
    return f"****{digits[-4:]}"


class SensitiveDataMasker:
    """Centralized sanitizer for logs, exception summaries, and audit payloads."""

    @classmethod
    def is_sensitive_key(cls, key: str) -> bool:
        lowered = key.strip().lower()
        return any(token in lowered for token in SENSITIVE_KEY_TOKENS)

    @classmethod
    def mask_text(cls, text: str) -> str:
        masked = _BEARER_RE.sub(f"Bearer {REDACTED}", text)
        masked = _URL_CRED_RE.sub(rf"\1{REDACTED}@", masked)
        masked = _KV_SECRET_RE.sub(rf"\1\2{REDACTED}", masked)
        masked = _ACCOUNT_NO_RE.sub(
            lambda m: f"{m.group(1)}{m.group(2)}{mask_account_number(m.group(3))}",
            masked,
        )
        return masked

    @classmethod
    def mask_value(cls, value: Any, key: str | None = None) -> Any:
        if key is not None and cls.is_sensitive_key(key):
            return REDACTED
        if key is not None and key.strip().lower() in {"account_no", "account_number"} and isinstance(value, str):
            return mask_account_number(value)
        if isinstance(value, dict):
            return {str(k): cls.mask_value(v, key=str(k)) for k, v in value.items()}
        if isinstance(value, list):
            return [cls.mask_value(item) for item in value]
        if isinstance(value, tuple):
            return tuple(cls.mask_value(item) for item in value)
        if isinstance(value, str):
            return cls.mask_text(value)
        return value


class MaskedJsonFormatter(logging.Formatter):
    """JSON log formatter enforcing SensitiveDataMasker on every emitted record."""

    def format(self, record: logging.LogRecord) -> str:
        payload: dict[str, Any] = {
            "timestamp_utc": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
            "level": record.levelname,
            "logger": record.name,
            "message": SensitiveDataMasker.mask_text(record.getMessage()),
        }
        extra_context = getattr(record, "context", None)
        if isinstance(extra_context, dict):
            payload["context"] = SensitiveDataMasker.mask_value(extra_context)
        if record.exc_info:
            payload["exception"] = SensitiveDataMasker.mask_text(self.formatException(record.exc_info))
        return json.dumps(payload, ensure_ascii=False)


def configure_logging(level: str = "INFO") -> logging.Logger:
    """Configure root IMS logger with masked JSON output."""
    logger = logging.getLogger("ims")
    logger.setLevel(getattr(logging, level.upper(), logging.INFO))
    logger.propagate = False
    if not logger.handlers:
        handler = logging.StreamHandler()
        handler.setFormatter(MaskedJsonFormatter())
        logger.addHandler(handler)
    return logger
