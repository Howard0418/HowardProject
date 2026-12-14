"""Windows Credential Manager (keyring/DPAPI) & InMemorySecretStore per docs/security.md §3."""

from __future__ import annotations

import re
from typing import Protocol

import keyring

SERVICE_NAME = "IMS-InvestmentMonitorSystem"
_KEY_PATTERN = re.compile(r"^ims:(mock|prod|local):[a-z0-9_]+:[a-zA-Z0-9._-]+$")


def build_secret_ref_key(environment: str, category: str, identifier: str) -> str:
    """Build and validate canonical secret_ref_key: ims:{environment}:{category}:{identifier}."""
    key = f"ims:{environment}:{category}:{identifier}"
    validate_secret_ref_key(key)
    return key


def validate_secret_ref_key(ref_key: str) -> None:
    if not _KEY_PATTERN.match(ref_key):
        raise ValueError(f"Invalid secret_ref_key format: {ref_key}")


class SecretStorePort(Protocol):
    """Abstract secret store interface; database stores only secret_ref_key, never plaintext."""

    def set_secret(self, ref_key: str, secret_value: str) -> None: ...
    def get_secret(self, ref_key: str) -> str | None: ...
    def delete_secret(self, ref_key: str) -> None: ...
    def has_secret(self, ref_key: str) -> bool: ...


class WindowsCredentialManagerStore:
    """Windows Credential Manager (DPAPI) backed secret store via keyring."""

    def __init__(self, service_name: str = SERVICE_NAME) -> None:
        self._service = service_name

    def set_secret(self, ref_key: str, secret_value: str) -> None:
        validate_secret_ref_key(ref_key)
        if not secret_value:
            raise ValueError("Secret value cannot be empty")
        keyring.set_password(self._service, ref_key, secret_value)

    def get_secret(self, ref_key: str) -> str | None:
        validate_secret_ref_key(ref_key)
        return keyring.get_password(self._service, ref_key)

    def delete_secret(self, ref_key: str) -> None:
        validate_secret_ref_key(ref_key)
        try:
            keyring.delete_password(self._service, ref_key)
        except keyring.errors.PasswordDeleteError:
            return

    def has_secret(self, ref_key: str) -> bool:
        return self.get_secret(ref_key) is not None


class InMemorySecretStore:
    """Ephemeral memory-only secret store for automated testing (never touches disk or OS vault)."""

    def __init__(self) -> None:
        self._store: dict[str, str] = {}

    def set_secret(self, ref_key: str, secret_value: str) -> None:
        validate_secret_ref_key(ref_key)
        if not secret_value:
            raise ValueError("Secret value cannot be empty")
        self._store[ref_key] = secret_value

    def get_secret(self, ref_key: str) -> str | None:
        validate_secret_ref_key(ref_key)
        return self._store.get(ref_key)

    def delete_secret(self, ref_key: str) -> None:
        validate_secret_ref_key(ref_key)
        self._store.pop(ref_key, None)

    def has_secret(self, ref_key: str) -> bool:
        validate_secret_ref_key(ref_key)
        return ref_key in self._store
