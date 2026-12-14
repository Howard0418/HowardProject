"""Read-only Brokers, Accounts, Orders, Executions & Market Data endpoints (§2.3–§2.5).

SECURITY GUARANTEE: ZERO place-order / modify-order / cancel-order endpoints exist.
"""

from __future__ import annotations

from decimal import Decimal
from typing import Literal
from uuid import uuid4

from fastapi import APIRouter, Depends, Query, Request
from pydantic import BaseModel, Field

from ims.presentation.api.envelope import ImsAppError, ok_response, require_csrf, require_session, utc_now_iso
from ims.presentation.api.state import build_historical_series

router = APIRouter(prefix="/api/v1", tags=["trading-readonly"])


class AccountCreatePayload(BaseModel):
    broker_code: str = Field(min_length=2, max_length=32)
    account_name: str = Field(min_length=1, max_length=80)
    account_no_last4: str = Field(pattern=r"^\d{4}$")
    market: Literal["TW", "US"]
    base_currency: Literal["TWD", "USD"]
    fee_discount_rate: str = Field(default="0.28")


class AccountPatchPayload(BaseModel):
    account_name: str | None = None
    enabled: bool | None = None
    fee_discount_rate: str | None = None


class InstrumentCreatePayload(BaseModel):
    market_code: Literal["TWSE", "TPEX", "NYSE", "NASDAQ"]
    symbol: str = Field(min_length=1, max_length=16)
    name: str = Field(min_length=1, max_length=80)
    asset_type: Literal["STOCK", "ETF"] = "STOCK"
    currency: Literal["TWD", "USD"] = "TWD"
    sector: str = "UNKNOWN"


@router.get("/brokers")
def list_brokers(
    request: Request,
    _session: dict[str, object] = Depends(require_session),
) -> dict[str, object]:
    return ok_response(request, {"items": request.app.state.runtime.brokers})


@router.get("/accounts")
def list_accounts(
    request: Request,
    _session: dict[str, object] = Depends(require_session),
) -> dict[str, object]:
    return ok_response(request, {"items": request.app.state.runtime.accounts})


@router.post("/accounts", status_code=201)
def create_account(
    payload: AccountCreatePayload,
    request: Request,
    session: dict[str, str] = Depends(require_csrf),
) -> dict[str, object]:
    state = request.app.state.runtime
    if state.env == "mock" and payload.broker_code not in {"MOCK_BROKER", "MANUAL"}:
        raise ImsAppError(
            code="BROKER_READONLY_BLOCKED",
            message="Mock 環境僅允許建立模擬或手動匯入帳戶，真實券商 API 已鎖定",
            status_code=403,
        )
    acc = {
        "account_id": f"acc-{uuid4().hex[:8]}",
        "broker_code": payload.broker_code,
        "account_name": payload.account_name,
        "masked_account_no": f"****{payload.account_no_last4}",
        "market": payload.market,
        "base_currency": payload.base_currency,
        "environment": state.env,
        "source": "MOCK_API" if payload.broker_code == "MOCK_BROKER" else "MANUAL",
        "connection_status": "CONNECTED" if payload.broker_code == "MOCK_BROKER" else "MANUAL_ONLY",
        "last_synced_at_utc": utc_now_iso(),
        "has_secret": False,
        "enabled": True,
        "fee_discount_rate": str(Decimal(payload.fee_discount_rate)),
    }
    state.accounts.append(acc)
    state.append_audit("ACCOUNT_CREATED", session["username"], acc["account_id"], f"新增帳戶 {acc['account_name']}")
    return ok_response(request, acc)


@router.patch("/accounts/{account_id}")
def patch_account(
    account_id: str,
    payload: AccountPatchPayload,
    request: Request,
    session: dict[str, str] = Depends(require_csrf),
) -> dict[str, object]:
    state = request.app.state.runtime
    acc = next((a for a in state.accounts if a["account_id"] == account_id), None)
    if not acc:
        raise ImsAppError(code="NOT_FOUND", message="找不到指定證券帳戶", status_code=404)
    if payload.account_name is not None:
        acc["account_name"] = payload.account_name
    if payload.enabled is not None:
        acc["enabled"] = payload.enabled
    if payload.fee_discount_rate is not None:
        acc["fee_discount_rate"] = str(Decimal(payload.fee_discount_rate))
    state.append_audit("ACCOUNT_UPDATED", session["username"], account_id, "更新帳戶設定")
    return ok_response(request, acc)


@router.post("/accounts/{account_id}/sync")
def sync_account_readonly(
    account_id: str,
    request: Request,
    session: dict[str, str] = Depends(require_csrf),
) -> dict[str, object]:
    state = request.app.state.runtime
    acc = next((a for a in state.accounts if a["account_id"] == account_id), None)
    if not acc:
        raise ImsAppError(code="NOT_FOUND", message="找不到指定證券帳戶", status_code=404)
    now = utc_now_iso()
    acc["last_synced_at_utc"] = now
    acc["connection_status"] = "CONNECTED"
    state.append_audit("ACCOUNT_SYNC_READONLY", session["username"], account_id, "執行唯讀同步")
    return ok_response(request, {"account_id": account_id, "synced_at_utc": now, "mode": "READ_ONLY"})


@router.get("/orders")
def list_orders(
    request: Request,
    account_id: str | None = None,
    status: str | None = None,
    symbol: str | None = None,
    _session: dict[str, object] = Depends(require_session),
) -> dict[str, object]:
    items = request.app.state.runtime.orders
    if account_id:
        items = [o for o in items if o["account_id"] == account_id]
    if status:
        items = [o for o in items if o["status"] == status]
    if symbol:
        items = [o for o in items if o["symbol"].upper() == symbol.upper()]
    return ok_response(request, {"items": items})


@router.get("/orders/{order_id}/history")
def order_history(
    order_id: str,
    request: Request,
    _session: dict[str, object] = Depends(require_session),
) -> dict[str, object]:
    history = request.app.state.runtime.order_histories.get(order_id)
    if history is None:
        raise ImsAppError(code="NOT_FOUND", message="找不到指定委託歷史紀錄", status_code=404)
    return ok_response(request, {"order_id": order_id, "history": history})


@router.get("/executions")
def list_executions(
    request: Request,
    symbol: str | None = None,
    _session: dict[str, object] = Depends(require_session),
) -> dict[str, object]:
    items = request.app.state.runtime.executions
    if symbol:
        items = [e for e in items if e["symbol"].upper() == symbol.upper()]
    return ok_response(request, {"items": items})


@router.get("/executions/{execution_id}/corrections")
def execution_corrections(
    execution_id: str,
    request: Request,
    _session: dict[str, object] = Depends(require_session),
) -> dict[str, object]:
    items = request.app.state.runtime.execution_corrections.get(execution_id, [])
    return ok_response(request, {"execution_id": execution_id, "items": items})


@router.get("/instruments")
def list_instruments(
    request: Request,
    _session: dict[str, object] = Depends(require_session),
) -> dict[str, object]:
    return ok_response(request, {"items": request.app.state.runtime.instruments})


@router.post("/instruments", status_code=201)
def create_instrument(
    payload: InstrumentCreatePayload,
    request: Request,
    session: dict[str, str] = Depends(require_csrf),
) -> dict[str, object]:
    state = request.app.state.runtime
    iid = f"inst-{payload.market_code.lower()}-{payload.symbol.lower()}"
    if any(i["instrument_id"] == iid for i in state.instruments):
        raise ImsAppError(code="DUPLICATE_RESOURCE", message="此標的已在監控清單中", status_code=409)
    inst = {
        "instrument_id": iid,
        "market_code": payload.market_code,
        "symbol": payload.symbol.upper(),
        "name": payload.name,
        "asset_type": payload.asset_type,
        "currency": payload.currency,
        "sector": payload.sector,
    }
    state.instruments.append(inst)
    state.append_audit("INSTRUMENT_ADDED", session["username"], iid, f"新增監控標的 {inst['symbol']}")
    return ok_response(request, inst)


@router.get("/quotes/latest")
def latest_quotes(
    request: Request,
    _session: dict[str, object] = Depends(require_session),
) -> dict[str, object]:
    return ok_response(request, {"items": list(request.app.state.runtime.quotes.values())})


@router.get("/quotes/{instrument_id}/history")
def quote_history(
    instrument_id: str,
    request: Request,
    range_key: Literal["1D", "1W", "1M", "3M", "1Y", "CUSTOM"] = Query(default="1M", alias="range"),
    _session: dict[str, object] = Depends(require_session),
) -> dict[str, object]:
    state = request.app.state.runtime
    q = state.quotes.get(instrument_id)
    if not q:
        raise ImsAppError(code="NOT_FOUND", message="找不到指定標的行情", status_code=404)
    days_map = {"1D": 1, "1W": 7, "1M": 30, "3M": 90, "1Y": 365, "CUSTOM": 60}
    series = build_historical_series(Decimal(q["last_price"]), days=days_map[range_key])
    return ok_response(
        request,
        {
            "instrument_id": instrument_id,
            "symbol": q["symbol"],
            "range": range_key,
            "source": q["source"],
            "series": series,
        },
    )
