"""MOD-08 Broker Integration Service (Read-Only Gate, Exponential Backoff & Cursor Backfill)."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from uuid import uuid4

from sqlalchemy import select
from sqlalchemy.orm import Session

from ims.application.accounts import AccountService
from ims.application.events import OutboxService
from ims.application.orders import OrderMonitoringService
from ims.domain.models.core import ExecutionEvent
from ims.domain.ports.adapters import BrokerAdapterPort
from ims.domain.ports.repositories import Environment
from ims.infrastructure.logging import SensitiveDataMasker
from ims.infrastructure.persistence.models import ApiConnectionStateModel, InstrumentModel


class ReadOnlyBlockerError(PermissionError):
    """Security Blocker raised when a broker adapter lacks verified read-only permissions."""


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _fmt_utc(dt: datetime) -> str:
    return dt.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")


class BrokerIntegrationService:
    def __init__(
        self,
        session: Session,
        environment: Environment,
        adapter: BrokerAdapterPort,
        outbox: OutboxService,
    ) -> None:
        self._session = session
        self._env = environment
        self._adapter = adapter
        self._outbox = outbox
        self._accounts = AccountService(session, environment)
        self._orders = OrderMonitoringService(session, environment, outbox)

    def _assert_read_only(self) -> None:
        if getattr(self._adapter, "read_only_verified", "UNKNOWN") != "CONFIRMED":
            raise ReadOnlyBlockerError(
                f"Security Blocker: adapter {self._adapter.adapter_name} is not verified read-only."
            )

    def _get_or_create_conn_state(self, account_id: str) -> ApiConnectionStateModel:
        key = f"broker:{self._adapter.adapter_name}:{account_id}"
        row = self._session.execute(
            select(ApiConnectionStateModel).where(
                ApiConnectionStateModel.environment == self._env,
                ApiConnectionStateModel.component_key == key,
            )
        ).scalar_one_or_none()
        if row is None:
            row = ApiConnectionStateModel(
                id=str(uuid4()),
                environment=self._env,
                component_key=key,
                component_type="BROKER",
                status="DISCONNECTED",
                consecutive_failures=0,
                updated_at_utc=_fmt_utc(_utc_now()),
            )
            self._session.add(row)
            self._session.flush()
        return row

    def _resolve_instrument_id(self, market_code: str, symbol: str) -> str:
        inst = self._session.execute(
            select(InstrumentModel).where(
                InstrumentModel.market_code == market_code,
                InstrumentModel.symbol == symbol,
            )
        ).scalar_one_or_none()
        if inst is None:
            raise ValueError(f"Instrument {market_code}:{symbol} is not registered.")
        return inst.id

    def sync_account(self, account_id: str) -> tuple[list[ExecutionEvent], str | None]:
        """Perform read-only sync of orders & cursor-based executions; emits connection/sync events."""
        self._assert_read_only()
        now_dt = _utc_now()
        now_str = _fmt_utc(now_dt)
        conn = self._get_or_create_conn_state(account_id)
        ckpt = self._accounts.get_or_create_checkpoint(account_id, self._adapter.adapter_name, "EXECUTIONS")

        try:
            was_down = conn.status in {"DISCONNECTED", "RECONNECTING", "DEGRADED"} and conn.consecutive_failures > 0
            orders = self._adapter.fetch_orders(account_id)
            for order_snap in orders:
                inst_id = self._resolve_instrument_id(order_snap.market_code, order_snap.symbol)
                self._orders.upsert_order(order_snap, inst_id)

            executions, next_cursor = self._adapter.fetch_executions(account_id, since_cursor=ckpt.last_cursor)
            ckpt.last_cursor = next_cursor
            ckpt.last_synced_at_utc = now_str
            ckpt.last_status = "SUCCESS"
            ckpt.last_error_summary = None
            ckpt.updated_at_utc = now_str

            conn.status = "CONNECTED"
            conn.last_heartbeat_at_utc = now_str
            conn.disconnected_since_utc = None
            conn.consecutive_failures = 0
            conn.next_reconnect_at_utc = None
            conn.last_error_code = None
            conn.last_error_message = None
            conn.updated_at_utc = now_str
            self._accounts.update_connection_status(account_id, "CONNECTED", synced=True)

            if was_down:
                self._outbox.enqueue_in_tx(
                    self._session,
                    event_type="ConnectionRestored",
                    aggregate_key=account_id,
                    idempotency_key=f"conn_restored:{account_id}:{now_str}",
                    source="MOD-08",
                    payload={"account_id": account_id, "adapter": self._adapter.adapter_name},
                )
            self._outbox.enqueue_in_tx(
                self._session,
                event_type="SyncCompleted",
                aggregate_key=account_id,
                idempotency_key=f"sync_ok:{account_id}:{next_cursor}:{now_str}",
                source="MOD-08",
                payload={"account_id": account_id, "executions_fetched": len(executions), "cursor": next_cursor},
            )
            self._session.flush()
            return executions, next_cursor
        except Exception as exc:  # noqa: BLE001
            conn.consecutive_failures += 1
            backoff_sec = min(10 * (2 ** (conn.consecutive_failures - 1)), 300)
            conn.status = "RECONNECTING"
            conn.disconnected_since_utc = conn.disconnected_since_utc or now_str
            conn.next_reconnect_at_utc = _fmt_utc(now_dt + timedelta(seconds=backoff_sec))
            conn.last_error_code = type(exc).__name__
            conn.last_error_message = SensitiveDataMasker.mask_text(str(exc))
            conn.updated_at_utc = now_str

            ckpt.last_status = "FAILED"
            ckpt.last_error_summary = conn.last_error_message
            ckpt.updated_at_utc = now_str
            self._accounts.update_connection_status(account_id, "DISCONNECTED")

            self._outbox.enqueue_in_tx(
                self._session,
                event_type="ConnectionLost",
                aggregate_key=account_id,
                idempotency_key=f"conn_lost:{account_id}:fail_{conn.consecutive_failures}",
                source="MOD-08",
                payload={"account_id": account_id, "error": conn.last_error_message, "backoff_sec": backoff_sec},
            )
            self._outbox.enqueue_in_tx(
                self._session,
                event_type="SyncFailed",
                aggregate_key=account_id,
                idempotency_key=f"sync_fail:{account_id}:fail_{conn.consecutive_failures}",
                source="MOD-08",
                payload={"account_id": account_id, "error": conn.last_error_message},
            )
            self._session.flush()
            return [], ckpt.last_cursor
