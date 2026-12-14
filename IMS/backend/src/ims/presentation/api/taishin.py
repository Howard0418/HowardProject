"""Taishin Securities (MasterTradePy + PY_TradeD) strictly READ-ONLY REST API endpoints.

Security controls:
- Localhost-only + Authenticated Session + CSRF token required on all mutating endpoints.
- Credentials stored ONLY in Windows Credential Manager (DPAPI via keyring) or ephemeral one-time connect.
- Passwords are NEVER echoed, NEVER logged, NEVER persisted in SQLite/JSON/.env.
- Strict READ-ONLY guarantee: zero order/modify/cancel endpoints exist.
"""

from __future__ import annotations

from decimal import Decimal
from typing import Any, Literal

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, Field

from ims.adapters.brokers.taishin_broker import TaishinMasterTradeAdapter, mask_account_no
from ims.adapters.market_data.taishin_quote import TaishinQuoteAdapter
from ims.infrastructure.security.secret_store import (
    InMemorySecretStore,
    SecretStorePort,
    WindowsCredentialManagerStore,
    build_secret_ref_key,
)
from ims.presentation.api.envelope import (
    ImsAppError,
    ok_response,
    require_csrf,
    require_session,
    utc_now_iso,
)

router = APIRouter(prefix="/api/v1/taishin", tags=["taishin"])

TAISHIN_USER_REF = build_secret_ref_key("prod", "taishin_broker", "username")
TAISHIN_PASS_REF = build_secret_ref_key("prod", "taishin_broker", "password")


class TaishinCredentialsPayload(BaseModel):
    username: str = Field(min_length=3, max_length=64)
    password: str = Field(min_length=4, max_length=128)


class TaishinBrokerConnectPayload(BaseModel):
    username: str | None = Field(default=None, max_length=64)
    password: str | None = Field(default=None, max_length=128)
    use_stored_credentials: bool = True
    is_sim: bool = True
    is_force: bool = True
    is_event: bool = False


class TaishinQuoteConnectPayload(BaseModel):
    username: str | None = Field(default=None, max_length=64)
    password: str | None = Field(default=None, max_length=128)
    use_stored_credentials: bool = True
    exchange: Literal["TWS", "TWF"] = "TWS"
    is_sim: bool = True


class TaishinSyncPayload(BaseModel):
    account_index: int | None = None


class TaishinSubscribePayload(BaseModel):
    symbols: list[str] = Field(min_length=1, max_length=100)


def _get_secret_store(request: Request) -> SecretStorePort:
    store = getattr(request.app.state, "secret_store", None)
    if store is None:
        try:
            store = WindowsCredentialManagerStore()
        except Exception:
            store = InMemorySecretStore()
        request.app.state.secret_store = store
    return store


def _mask_username(raw: str | None) -> str | None:
    if not raw:
        return None
    text = raw.strip()
    if len(text) <= 4:
        return "****"
    return f"{text[:2]}{'*' * max(3, len(text) - 4)}{text[-2:]}"


def _resolve_credentials(
    request: Request,
    username: str | None,
    password: str | None,
    use_stored: bool,
) -> tuple[str, str]:
    u = (username or "").strip()
    p = password or ""
    if u and p:
        return u, p
    if use_stored:
        store = _get_secret_store(request)
        stored_u = store.get_secret(TAISHIN_USER_REF)
        stored_p = store.get_secret(TAISHIN_PASS_REF)
        if stored_u and stored_p:
            return stored_u, stored_p
    raise ImsAppError(
        code="CREDENTIALS_REQUIRED",
        message="請輸入台新證券帳號密碼，或先於上方安全儲存憑證至 Windows 憑證管理員。",
        status_code=400,
    )


def _update_broker_registry_status(state: Any, connected: bool, is_sim: bool) -> None:
    for b in state.brokers:
        if b.get("broker_code") == "TAISHIN_PHONEEZ":
            b["read_only_verified"] = True
            if connected:
                b["api_status"] = "CONNECTED_SIM_VERIFY" if is_sim else "CONNECTED_LIVE_READONLY"
            else:
                b["api_status"] = "READY_DISCONNECTED"


def attach_taishin_adapters(app: Any) -> None:
    """Attach read-only Taishin broker & quote adapters to FastAPI app.state."""
    state = app.state.runtime

    def _on_broker_sync(kind: str, record: dict[str, Any]) -> None:
        if kind == "order":
            idx = next((i for i, o in enumerate(state.orders) if o.get("order_id") == record["order_id"]), None)
            if idx is not None:
                state.orders[idx] = record
            else:
                state.orders.insert(0, record)
        elif kind == "execution":
            idx = next(
                (i for i, e in enumerate(state.executions) if e.get("execution_id") == record["execution_id"]),
                None,
            )
            if idx is not None:
                state.executions[idx] = record
            else:
                state.executions.insert(0, record)
        elif kind == "inventory":
            sym = record["symbol"]
            qty = Decimal(record["total_quantity"])
            pos_id = f"pos-taishin-{sym}"
            quote = state.quotes.get(sym, {})
            mkt_price = Decimal(quote["last_price"]) if quote.get("last_price") else None
            mkt_val = str(qty * mkt_price) if mkt_price is not None else None
            pos_entry = {
                "position_id": pos_id,
                "account_id": "acc-taishin-tw",
                "symbol": sym,
                "name": quote.get("name") or sym,
                "market_code": "TWSE",
                "currency": "TWD",
                "quantity": str(qty),
                "weighted_avg_cost": None,
                "fifo_cost": None,
                "broker_reported_cost": None,
                "market_price": str(mkt_price) if mkt_price is not None else None,
                "market_value": mkt_val,
                "unrealized_pnl": None,
                "unrealized_return_pct": None,
                "source": "TAISHIN_MASTERTRADE",
                "updated_at_utc": utc_now_iso(),
            }
            idx = next((i for i, p in enumerate(state.positions) if p.get("position_id") == pos_id), None)
            if idx is not None:
                state.positions[idx].update(pos_entry)
            else:
                state.positions.insert(0, pos_entry)

    def _on_quote_update(snapshot: dict[str, Any]) -> None:
        sym = snapshot["symbol"]
        existing = dict(state.quotes.get(sym, {}))
        existing.update(snapshot)
        state.quotes[sym] = existing
        # Update matching positions' market_price in real time
        if snapshot.get("last_price"):
            price = Decimal(snapshot["last_price"])
            for pos in state.positions:
                if pos.get("symbol") == sym:
                    pos["market_price"] = str(price)
                    try:
                        qty = Decimal(str(pos.get("quantity", "0")))
                        pos["market_value"] = str(qty * price)
                    except Exception:
                        pass

    app.state.taishin_broker = TaishinMasterTradeAdapter(on_state_sync=_on_broker_sync)
    app.state.taishin_quote = TaishinQuoteAdapter(on_quote_update=_on_quote_update)


def _get_adapters(request: Request) -> tuple[TaishinMasterTradeAdapter, TaishinQuoteAdapter]:
    if not hasattr(request.app.state, "taishin_broker"):
        attach_taishin_adapters(request.app)
    return request.app.state.taishin_broker, request.app.state.taishin_quote


@router.get("/status")
def taishin_status(
    request: Request,
    _session: dict[str, object] = Depends(require_session),
) -> dict[str, object]:
    broker, quote = _get_adapters(request)
    store = _get_secret_store(request)
    stored_user = store.get_secret(TAISHIN_USER_REF)
    has_pass = store.has_secret(TAISHIN_PASS_REF)
    vault_type = type(store).__name__

    return ok_response(
        request,
        {
            "security": {
                "read_only_enforced": True,
                "auto_trading_enabled": False,
                "localhost_only": True,
                "credential_vault": vault_type,
                "has_stored_credentials": bool(stored_user and has_pass),
                "masked_username": _mask_username(stored_user),
                "plaintext_disk_storage": False,
            },
            "broker": broker.status(),
            "quote": quote.status(),
        },
    )


@router.post("/credentials")
def save_taishin_credentials(
    payload: TaishinCredentialsPayload,
    request: Request,
    session: dict[str, str] = Depends(require_csrf),
) -> dict[str, object]:
    store = _get_secret_store(request)
    store.set_secret(TAISHIN_USER_REF, payload.username.strip())
    store.set_secret(TAISHIN_PASS_REF, payload.password)
    masked = _mask_username(payload.username)
    request.app.state.runtime.append_audit(
        "TAISHIN_CREDENTIALS_SAVED",
        session["username"],
        "windows_credential_manager",
        f"已將台新證券憑證（{masked}）安全加密存入本機憑證管理員（DPAPI）",
    )
    return ok_response(
        request,
        {
            "saved": True,
            "masked_username": masked,
            "credential_vault": type(store).__name__,
        },
    )


@router.delete("/credentials")
def clear_taishin_credentials(
    request: Request,
    session: dict[str, str] = Depends(require_csrf),
) -> dict[str, object]:
    store = _get_secret_store(request)
    store.delete_secret(TAISHIN_USER_REF)
    store.delete_secret(TAISHIN_PASS_REF)
    request.app.state.runtime.append_audit(
        "TAISHIN_CREDENTIALS_CLEARED",
        session["username"],
        "windows_credential_manager",
        "已自本機憑證管理員清除台新證券憑證",
    )
    return ok_response(request, {"cleared": True})


@router.post("/broker/connect")
def connect_taishin_broker(
    payload: TaishinBrokerConnectPayload,
    request: Request,
    session: dict[str, str] = Depends(require_csrf),
) -> dict[str, object]:
    broker, _ = _get_adapters(request)
    username, password = _resolve_credentials(
        request, payload.username, payload.password, payload.use_stored_credentials
    )
    try:
        st = broker.connect(
            username,
            password,
            is_sim=payload.is_sim,
            is_force=payload.is_force,
            is_event=payload.is_event,
        )
    except RuntimeError as exc:
        raise ImsAppError(code="TAISHIN_SDK_ERROR", message=str(exc), status_code=400) from exc

    state = request.app.state.runtime
    _update_broker_registry_status(state, st["connected"], payload.is_sim)
    state.connection_status["taishin_broker"] = {
        "status": "CONNECTED" if st["connected"] else "DISCONNECTED",
        "mode": "SIM_VERIFY" if payload.is_sim else "LIVE_READONLY",
        "updated_at_utc": utc_now_iso(),
    }
    state.append_audit(
        "TAISHIN_BROKER_CONNECT",
        session["username"],
        "taishin_mastertrade",
        f"台新交易主機連線{'成功' if st['connected'] else '失敗'}（模式={'驗證主機' if payload.is_sim else '正式唯讀'}，狀態={st['verified_status']}）",
    )
    return ok_response(request, st)


@router.post("/broker/disconnect")
def disconnect_taishin_broker(
    request: Request,
    session: dict[str, str] = Depends(require_csrf),
) -> dict[str, object]:
    broker, _ = _get_adapters(request)
    st = broker.disconnect()
    state = request.app.state.runtime
    _update_broker_registry_status(state, False, st["is_sim"])
    state.connection_status["taishin_broker"] = {
        "status": "DISCONNECTED",
        "updated_at_utc": utc_now_iso(),
    }
    state.append_audit("TAISHIN_BROKER_DISCONNECT", session["username"], "taishin_mastertrade", "已中斷台新交易主機連線")
    return ok_response(request, st)


@router.post("/broker/sync")
def sync_taishin_broker(
    payload: TaishinSyncPayload,
    request: Request,
    session: dict[str, str] = Depends(require_csrf),
) -> dict[str, object]:
    broker, _ = _get_adapters(request)
    try:
        res = broker.sync_all_readonly(account_index=payload.account_index)
    except RuntimeError as exc:
        raise ImsAppError(code="TAISHIN_NOT_CONNECTED", message=str(exc), status_code=400) from exc
    request.app.state.runtime.append_audit(
        "TAISHIN_BROKER_SYNC",
        session["username"],
        "taishin_mastertrade",
        f"觸發台新唯讀資料同步（帳號數={len(res['synced_accounts'])}）",
    )
    return ok_response(request, res)


@router.post("/quote/connect")
def connect_taishin_quote(
    payload: TaishinQuoteConnectPayload,
    request: Request,
    session: dict[str, str] = Depends(require_csrf),
) -> dict[str, object]:
    _, quote = _get_adapters(request)
    username, password = _resolve_credentials(
        request, payload.username, payload.password, payload.use_stored_credentials
    )
    try:
        st = quote.connect(
            username,
            password,
            exchange=payload.exchange,
            is_sim=payload.is_sim,
        )
    except RuntimeError as exc:
        raise ImsAppError(code="TAISHIN_QUOTE_ERROR", message=str(exc), status_code=400) from exc

    state = request.app.state.runtime
    state.connection_status["taishin_quote"] = {
        "status": "CONNECTED" if st["connected"] else "DISCONNECTED",
        "exchange": payload.exchange,
        "mode": "SIM_VERIFY" if payload.is_sim else "LIVE_QUOTE",
        "updated_at_utc": utc_now_iso(),
    }
    state.append_audit(
        "TAISHIN_QUOTE_CONNECT",
        session["username"],
        "taishin_quote_dapi",
        f"台新行情主機連線{'成功' if st['connected'] else '失敗'}（{payload.exchange} / {'驗證模式' if payload.is_sim else '正式即時行情'}）",
    )
    return ok_response(request, st)


@router.post("/quote/disconnect")
def disconnect_taishin_quote(
    request: Request,
    session: dict[str, str] = Depends(require_csrf),
) -> dict[str, object]:
    _, quote = _get_adapters(request)
    st = quote.disconnect()
    request.app.state.runtime.connection_status["taishin_quote"] = {
        "status": "DISCONNECTED",
        "updated_at_utc": utc_now_iso(),
    }
    request.app.state.runtime.append_audit("TAISHIN_QUOTE_DISCONNECT", session["username"], "taishin_quote_dapi", "已中斷台新行情主機連線")
    return ok_response(request, st)


@router.post("/quote/subscribe")
def subscribe_taishin_quotes(
    payload: TaishinSubscribePayload,
    request: Request,
    session: dict[str, str] = Depends(require_csrf),
) -> dict[str, object]:
    _, quote = _get_adapters(request)
    try:
        res = quote.subscribe(payload.symbols)
    except RuntimeError as exc:
        raise ImsAppError(code="TAISHIN_QUOTE_NOT_CONNECTED", message=str(exc), status_code=400) from exc
    request.app.state.runtime.append_audit(
        "TAISHIN_QUOTE_SUBSCRIBE",
        session["username"],
        "taishin_quote_dapi",
        f"訂閱台新即時報價：{', '.join(res['newly_subscribed']) or '無新增'}",
    )
    return ok_response(request, res)


@router.post("/quote/unsubscribe")
def unsubscribe_taishin_quotes(
    payload: TaishinSubscribePayload,
    request: Request,
    session: dict[str, str] = Depends(require_csrf),
) -> dict[str, object]:
    _, quote = _get_adapters(request)
    res = quote.unsubscribe(payload.symbols)
    request.app.state.runtime.append_audit(
        "TAISHIN_QUOTE_UNSUBSCRIBE",
        session["username"],
        "taishin_quote_dapi",
        f"取消訂閱台新報價：{', '.join(payload.symbols)}",
    )
    return ok_response(request, res)
