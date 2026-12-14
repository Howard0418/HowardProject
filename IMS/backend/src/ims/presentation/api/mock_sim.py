"""Mock simulation control endpoints — STRICTLY mounted ONLY when IMS_ENV=mock (§2.11)."""

from __future__ import annotations

from decimal import Decimal
from typing import Literal
from uuid import uuid4

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel

from ims.presentation.api.envelope import ImsAppError, dec_str, metric, ok_response, require_csrf, utc_now_iso

router = APIRouter(prefix="/api/v1/mock/simulate", tags=["mock-simulation"])


class SimQuotePayload(BaseModel):
    instrument_id: str
    last_price: str
    is_stale: bool = False
    freshness_status: Literal["REALTIME_MOCK", "DELAYED", "STALE"] = "REALTIME_MOCK"


class SimExecutionPayload(BaseModel):
    instrument_id: str = "inst-tw-2330"
    symbol: str = "2330"
    name: str = "台積電"
    side: Literal["BUY", "SELL"] = "BUY"
    quantity: str = "100"
    price: str = "1065.00"


class SimDisconnectPayload(BaseModel):
    target: Literal["broker", "market_data", "fx"] = "broker"
    connected: bool = False


@router.post("/quote")
def simulate_quote(
    payload: SimQuotePayload,
    request: Request,
    session: dict[str, str] = Depends(require_csrf),
) -> dict[str, object]:
    state = request.app.state.runtime
    q = state.quotes.get(payload.instrument_id)
    if not q:
        raise ImsAppError(code="NOT_FOUND", message="找不到指定模擬標的", status_code=404)
    new_price = Decimal(payload.last_price)
    prev_close = Decimal(q["prev_close"])
    change = (new_price - prev_close).quantize(Decimal("0.01"))
    change_pct = ((change / prev_close) * Decimal("100")).quantize(Decimal("0.01")) if prev_close > 0 else Decimal("0.00")
    now = utc_now_iso()
    q["last_price"] = dec_str(new_price.quantize(Decimal("0.01")))
    q["change"] = dec_str(change)
    q["change_pct"] = dec_str(change_pct)
    q["is_stale"] = payload.is_stale
    q["freshness_status"] = "STALE" if payload.is_stale else payload.freshness_status
    q["quote_time_utc"] = now
    q["received_at_utc"] = now
    state.append_audit("MOCK_SIM_QUOTE", session["username"], payload.instrument_id, f"注入模擬報價 {q['last_price']}")
    return ok_response(request, q)


@router.post("/execution")
def simulate_execution(
    payload: SimExecutionPayload,
    request: Request,
    session: dict[str, str] = Depends(require_csrf),
) -> dict[str, object]:
    state = request.app.state.runtime
    qty = Decimal(payload.quantity)
    price = Decimal(payload.price)
    gross = (qty * price).quantize(Decimal("0.01"))
    now = utc_now_iso()
    exe = {
        "execution_id": f"exe-sim-{uuid4().hex[:8]}",
        "order_id": "ord-mock-001",
        "account_id": "acc-mock-tw-01",
        "instrument_id": payload.instrument_id,
        "market_code": "TWSE",
        "symbol": payload.symbol,
        "name": payload.name,
        "side": payload.side,
        "quantity": dec_str(qty),
        "price": dec_str(price.quantize(Decimal("0.01"))),
        "gross_amount": dec_str(gross),
        "fee": metric("42.00", "ESTIMATED"),
        "tax": metric("0.00", "ACTUAL"),
        "currency": "TWD",
        "source": "MOCK_API",
        "environment": "mock",
        "executed_at_utc": now,
    }
    state.executions.insert(0, exe)
    state.notification_history.insert(
        0,
        {
            "delivery_id": f"ntf-sim-{uuid4().hex[:8]}",
            "rule_type": "EXECUTION_FILLED",
            "channel": "WEB",
            "priority": "CRITICAL",
            "title": f"[MOCK] {payload.symbol} {payload.name} 模擬成交 {payload.quantity} 股",
            "body": f"[MOCK] {payload.side} {payload.quantity} 股 @ {payload.price}",
            "status": "DELIVERED_CONFIRMED",
            "is_read": False,
            "created_at_utc": now,
        },
    )
    state.append_audit("MOCK_SIM_EXECUTION", session["username"], exe["execution_id"], f"注入模擬成交 {payload.symbol}")
    return ok_response(request, exe)


@router.post("/disconnect")
def simulate_disconnect(
    payload: SimDisconnectPayload,
    request: Request,
    session: dict[str, str] = Depends(require_csrf),
) -> dict[str, object]:
    state = request.app.state.runtime
    conn = state.connection_status.setdefault(payload.target, {"source": "MOCK_API"})
    conn["status"] = "CONNECTED" if payload.connected else "DISCONNECTED"
    conn["last_heartbeat_utc"] = utc_now_iso()
    state.append_audit(
        "MOCK_SIM_CONNECTION",
        session["username"],
        payload.target,
        f"模擬連線狀態切換為 {conn['status']}",
    )
    return ok_response(request, {"target": payload.target, **conn})
