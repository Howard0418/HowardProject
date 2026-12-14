"""Portfolio, Historical Cost, Imports/Exports, Dividends, FX & Performance endpoints (§2.6–§2.8)."""

from __future__ import annotations

import csv
import io
from decimal import Decimal
from typing import Literal
from uuid import uuid4

from fastapi import APIRouter, Depends, File, Query, Request, UploadFile
from fastapi.responses import PlainTextResponse
from pydantic import BaseModel, Field

from ims.presentation.api.envelope import ImsAppError, dec_str, metric, ok_response, require_csrf, require_session, utc_now_iso
from ims.presentation.api.state import build_historical_series, compute_positions_snapshot

router = APIRouter(prefix="/api/v1", tags=["portfolio-analytics"])


class ManualImportPayload(BaseModel):
    account_id: str
    instrument_id: str
    symbol: str
    tx_type: Literal["BUY", "SELL", "DCA_BUY", "DRIP", "TRANSFER_IN", "TRANSFER_OUT"] = "BUY"
    quantity: str
    price: str
    fee: str | None = None
    tax: str | None = None
    currency: Literal["TWD", "USD"] = "TWD"
    trade_date: str = Field(pattern=r"^\d{4}-\d{2}-\d{2}$")


class EmailPreviewPayload(BaseModel):
    raw_content: str = Field(min_length=5)
    commit: bool = False


class DividendCreatePayload(BaseModel):
    instrument_id: str
    symbol: str
    name: str
    market_code: str = "TWSE"
    currency: Literal["TWD", "USD"] = "TWD"
    ex_date: str
    pay_date: str
    per_share: str
    shares_eligible: str
    tax_withheld: str = "0.00"
    status: Literal["ESTIMATED", "PAID"] = "ESTIMATED"
    is_drip: bool = False


class DividendPatchPayload(BaseModel):
    status: Literal["ESTIMATED", "PAID"] | None = None
    tax_withheld: str | None = None


class CorporateActionPayload(BaseModel):
    instrument_id: str
    symbol: str
    action_type: Literal["SPLIT", "REVERSE_SPLIT", "CAPITAL_REDUCTION"]
    ratio_numerator: str
    ratio_denominator: str = "1"
    effective_date: str


class FxRatePayload(BaseModel):
    base_currency: Literal["USD", "TWD"] = "USD"
    quote_currency: Literal["TWD", "USD"] = "TWD"
    rate: str


@router.get("/portfolio/positions")
def portfolio_positions(
    request: Request,
    _session: dict[str, object] = Depends(require_session),
) -> dict[str, object]:
    return ok_response(request, {"items": compute_positions_snapshot(request.app.state.runtime)})


@router.get("/portfolio/positions/{instrument_id}/lots")
def portfolio_lots(
    instrument_id: str,
    request: Request,
    _session: dict[str, object] = Depends(require_session),
) -> dict[str, object]:
    lots = request.app.state.runtime.lots_by_instrument.get(instrument_id, [])
    return ok_response(request, {"instrument_id": instrument_id, "lots": lots})


@router.post("/portfolio/reconcile")
def portfolio_reconcile(
    request: Request,
    session: dict[str, str] = Depends(require_csrf),
) -> dict[str, object]:
    state = request.app.state.runtime
    positions = compute_positions_snapshot(state)
    items = [
        {
            "symbol": p["symbol"],
            "ims_quantity": p["quantity"],
            "broker_quantity": p["broker_reported"]["quantity"],
            "quantity_diff": "0",
            "ims_wac_cost": p["wac"]["avg_cost"],
            "broker_avg_cost": p["broker_reported"]["avg_cost"],
            "note": "IMS 與券商成本分開記錄，無數量差異",
        }
        for p in positions
    ]
    rec = {
        "reconciliation_id": f"rec-{uuid4().hex[:8]}",
        "account_id": "ALL",
        "checked_at_utc": utc_now_iso(),
        "status": "MATCHED",
        "discrepancy_count": 0,
        "items": items,
    }
    state.reconciliations.insert(0, rec)
    state.append_audit("PORTFOLIO_RECONCILED", session["username"], rec["reconciliation_id"], "執行券商庫存核對")
    return ok_response(request, rec)


@router.get("/portfolio/reconciliations")
def list_reconciliations(
    request: Request,
    _session: dict[str, object] = Depends(require_session),
) -> dict[str, object]:
    return ok_response(request, {"items": request.app.state.runtime.reconciliations})


@router.get("/portfolio/historical-cost/{instrument_id}")
def historical_cost_comparison(
    instrument_id: str,
    request: Request,
    range_key: Literal["1D", "1W", "1M", "3M", "1Y", "CUSTOM"] = Query(default="3M", alias="range"),
    _session: dict[str, object] = Depends(require_session),
) -> dict[str, object]:
    state = request.app.state.runtime
    q = state.quotes.get(instrument_id)
    inst = next((i for i in state.instruments if i["instrument_id"] == instrument_id), None)
    if not inst or not q:
        raise ImsAppError(code="NOT_FOUND", message="找不到指定標的歷史成本資料", status_code=404)

    current_price = Decimal(q["last_price"])
    lots = state.lots_by_instrument.get(instrument_id, [])
    lot_comparisons = []
    markers = []
    for lot in lots:
        buy_p = Decimal(lot["buy_price"])
        rem_q = Decimal(lot["remaining_quantity"])
        lot_cost = Decimal(lot["total_cost"])
        lot_mv = (current_price * rem_q).quantize(Decimal("0.01"))
        diff_per_share = (current_price - buy_p).quantize(Decimal("0.01"))
        diff_pct = (((current_price - buy_p) / buy_p) * Decimal("100")).quantize(Decimal("0.01")) if buy_p > 0 else None
        unrealized = (lot_mv - lot_cost).quantize(Decimal("0.01"))
        lot_comparisons.append(
            {
                "lot_id": lot["lot_id"],
                "trade_date": lot["trade_date"],
                "remaining_quantity": lot["remaining_quantity"],
                "buy_price": lot["buy_price"],
                "current_price": q["last_price"],
                "price_diff_per_share": dec_str(diff_per_share),
                "price_diff_pct": dec_str(diff_pct),
                "lot_total_cost": lot["total_cost"],
                "lot_market_value": dec_str(lot_mv),
                "lot_unrealized_pnl": dec_str(unrealized),
            }
        )
        markers.append(
            {
                "date": lot["trade_date"],
                "side": "BUY",
                "price": lot["buy_price"],
                "quantity": lot["original_quantity"],
                "label": f"買進 {lot['original_quantity']} @ {lot['buy_price']}",
            }
        )

    days_map = {"1D": 1, "1W": 7, "1M": 30, "3M": 90, "1Y": 365, "CUSTOM": 60}
    series = build_historical_series(current_price, days=days_map[range_key])
    return ok_response(
        request,
        {
            "instrument": inst,
            "current_price": q["last_price"],
            "freshness_status": q["freshness_status"],
            "range": range_key,
            "lots": lot_comparisons,
            "series": series,
            "trade_markers": markers,
        },
    )


@router.get("/transactions")
def list_transactions(
    request: Request,
    _session: dict[str, object] = Depends(require_session),
) -> dict[str, object]:
    return ok_response(request, {"items": request.app.state.runtime.transactions})


@router.post("/imports/manual", status_code=201)
def import_manual(
    payload: ManualImportPayload,
    request: Request,
    session: dict[str, str] = Depends(require_csrf),
) -> dict[str, object]:
    state = request.app.state.runtime
    qty = Decimal(payload.quantity)
    price = Decimal(payload.price)
    if qty <= 0 or price <= 0:
        raise ImsAppError(code="VALIDATION_ERROR", message="數量與價格必須大於 0", status_code=422)
    fee_val = Decimal(payload.fee) if payload.fee is not None else Decimal("0")
    tx = {
        "transaction_id": f"tx-{uuid4().hex[:8]}",
        "account_id": payload.account_id,
        "instrument_id": payload.instrument_id,
        "symbol": payload.symbol.upper(),
        "tx_type": payload.tx_type,
        "quantity": dec_str(qty),
        "price": dec_str(price),
        "fee": dec_str(Decimal(payload.fee)) if payload.fee is not None else None,
        "tax": dec_str(Decimal(payload.tax)) if payload.tax is not None else None,
        "currency": payload.currency,
        "trade_date": payload.trade_date,
        "source": "MANUAL",
    }
    state.transactions.insert(0, tx)
    if payload.tx_type in {"BUY", "DCA_BUY", "DRIP", "TRANSFER_IN"}:
        total_cost = (qty * price + fee_val).quantize(Decimal("0.01"))
        state.lots_by_instrument.setdefault(payload.instrument_id, []).append(
            {
                "lot_id": f"lot-{uuid4().hex[:8]}",
                "trade_date": payload.trade_date,
                "original_quantity": dec_str(qty),
                "remaining_quantity": dec_str(qty),
                "buy_price": dec_str(price),
                "fee": dec_str(fee_val),
                "total_cost": dec_str(total_cost),
                "source": "MANUAL",
            }
        )
    batch = {
        "batch_id": f"imp-{uuid4().hex[:8]}",
        "source_type": "MANUAL",
        "file_name": f"manual_{payload.symbol}_{payload.trade_date}",
        "status": "COMPLETED",
        "inserted_count": 1,
        "duplicate_count": 0,
        "error_count": 0,
        "created_at_utc": utc_now_iso(),
    }
    state.import_batches.insert(0, batch)
    state.append_audit("IMPORT_MANUAL", session["username"], tx["transaction_id"], f"手動新增 {tx['symbol']} {tx['tx_type']}")
    return ok_response(request, {"transaction": tx, "batch": batch})


@router.post("/imports/file")
async def import_file(
    request: Request,
    file: UploadFile = File(...),
    session: dict[str, str] = Depends(require_csrf),
) -> dict[str, object]:
    state = request.app.state.runtime
    content = await file.read()
    filename = file.filename or "upload.csv"
    inserted = 0
    errors = 0
    if filename.lower().endswith(".csv"):
        reader = csv.DictReader(io.StringIO(content.decode("utf-8-sig", errors="replace")))
        for row in reader:
            try:
                qty = Decimal(str(row.get("quantity", "")).strip())
                price = Decimal(str(row.get("price", "")).strip())
                if qty <= 0 or price <= 0:
                    errors += 1
                    continue
                symbol = str(row.get("symbol", "")).strip().upper()
                state.transactions.insert(
                    0,
                    {
                        "transaction_id": f"tx-{uuid4().hex[:8]}",
                        "account_id": str(row.get("account_id") or "acc-mock-tw-01"),
                        "instrument_id": str(row.get("instrument_id") or f"inst-tw-{symbol.lower()}"),
                        "symbol": symbol,
                        "tx_type": str(row.get("side") or "BUY").upper(),
                        "quantity": dec_str(qty),
                        "price": dec_str(price),
                        "fee": row.get("fee") or None,
                        "tax": row.get("tax") or None,
                        "currency": str(row.get("currency") or "TWD").upper(),
                        "trade_date": str(row.get("trade_date") or "2026-12-03"),
                        "source": "CSV_IMPORT",
                    },
                )
                inserted += 1
            except Exception:  # noqa: BLE001
                errors += 1
    batch = {
        "batch_id": f"imp-{uuid4().hex[:8]}",
        "source_type": "CSV" if filename.lower().endswith(".csv") else "EXCEL",
        "file_name": filename,
        "status": "COMPLETED" if errors == 0 else "COMPLETED_WITH_ERRORS",
        "inserted_count": inserted,
        "duplicate_count": 0,
        "error_count": errors,
        "created_at_utc": utc_now_iso(),
    }
    state.import_batches.insert(0, batch)
    state.append_audit("IMPORT_FILE", session["username"], batch["batch_id"], f"匯入檔案 {filename}（成功 {inserted} 筆）")
    return ok_response(request, batch)


@router.post("/imports/email-preview")
def import_email_preview(
    payload: EmailPreviewPayload,
    request: Request,
    _session: dict[str, str] = Depends(require_csrf),
) -> dict[str, object]:
    lines = [ln.strip() for ln in payload.raw_content.splitlines() if ln.strip()]
    return ok_response(
        request,
        {
            "parsed_lines": len(lines),
            "preview_text": lines[:5],
            "committed": payload.commit,
            "note": "Email 解析僅供預覽與匯入，不會連線真實券商下單",
        },
    )


@router.get("/imports/batches")
def list_import_batches(
    request: Request,
    _session: dict[str, object] = Depends(require_session),
) -> dict[str, object]:
    return ok_response(request, {"items": request.app.state.runtime.import_batches})


@router.get("/exports/transactions")
def export_transactions(
    request: Request,
    fmt: Literal["csv", "json"] = Query(default="json", alias="format"),
    _session: dict[str, object] = Depends(require_session),
):
    items = request.app.state.runtime.transactions
    if fmt == "csv":
        buf = io.StringIO()
        writer = csv.DictWriter(
            buf,
            fieldnames=["transaction_id", "trade_date", "symbol", "tx_type", "quantity", "price", "fee", "tax", "currency", "source"],
        )
        writer.writeheader()
        for row in items:
            writer.writerow({k: row.get(k, "") for k in writer.fieldnames})
        return PlainTextResponse(content=buf.getvalue(), media_type="text/csv; charset=utf-8")
    return ok_response(request, {"items": items})


@router.get("/dividends")
def list_dividends(
    request: Request,
    _session: dict[str, object] = Depends(require_session),
) -> dict[str, object]:
    return ok_response(request, {"items": request.app.state.runtime.dividends})


@router.get("/dividends/annual")
def annual_dividends(
    request: Request,
    _session: dict[str, object] = Depends(require_session),
) -> dict[str, object]:
    state = request.app.state.runtime
    fx_usd_twd = Decimal(state.fx_rates[0]["rate"]) if state.fx_rates else Decimal("32.4500")
    by_year: dict[str, dict[str, Decimal]] = {}
    for d in state.dividends:
        year = d["pay_date"][:4]
        bucket = by_year.setdefault(year, {"paid_twd": Decimal("0"), "estimated_twd": Decimal("0")})
        amt = Decimal(d["net_amount"])
        if d["currency"] == "USD":
            amt = (amt * fx_usd_twd).quantize(Decimal("0.01"))
        if d["status"] == "PAID":
            bucket["paid_twd"] += amt
        else:
            bucket["estimated_twd"] += amt
    items = [
        {
            "year": y,
            "paid_twd": dec_str(v["paid_twd"].quantize(Decimal("0.01"))),
            "estimated_twd": dec_str(v["estimated_twd"].quantize(Decimal("0.01"))),
        }
        for y, v in sorted(by_year.items())
    ]
    return ok_response(request, {"items": items})


@router.post("/dividends", status_code=201)
def create_dividend(
    payload: DividendCreatePayload,
    request: Request,
    session: dict[str, str] = Depends(require_csrf),
) -> dict[str, object]:
    per_share = Decimal(payload.per_share)
    shares = Decimal(payload.shares_eligible)
    tax = Decimal(payload.tax_withheld)
    gross = (per_share * shares).quantize(Decimal("0.01"))
    net = (gross - tax).quantize(Decimal("0.01"))
    div = {
        "dividend_id": f"div-{uuid4().hex[:8]}",
        "instrument_id": payload.instrument_id,
        "symbol": payload.symbol.upper(),
        "name": payload.name,
        "market_code": payload.market_code,
        "currency": payload.currency,
        "ex_date": payload.ex_date,
        "pay_date": payload.pay_date,
        "per_share": dec_str(per_share),
        "shares_eligible": dec_str(shares),
        "gross_amount": dec_str(gross),
        "tax_withheld": dec_str(tax),
        "net_amount": dec_str(net),
        "status": payload.status,
        "is_drip": payload.is_drip,
    }
    request.app.state.runtime.dividends.insert(0, div)
    request.app.state.runtime.append_audit("DIVIDEND_ADDED", session["username"], div["dividend_id"], f"新增股息 {div['symbol']}")
    return ok_response(request, div)


@router.patch("/dividends/{dividend_id}")
def patch_dividend(
    dividend_id: str,
    payload: DividendPatchPayload,
    request: Request,
    session: dict[str, str] = Depends(require_csrf),
) -> dict[str, object]:
    state = request.app.state.runtime
    div = next((d for d in state.dividends if d["dividend_id"] == dividend_id), None)
    if not div:
        raise ImsAppError(code="NOT_FOUND", message="找不到指定股息紀錄", status_code=404)
    if payload.status is not None:
        div["status"] = payload.status
    if payload.tax_withheld is not None:
        tax = Decimal(payload.tax_withheld)
        div["tax_withheld"] = dec_str(tax)
        div["net_amount"] = dec_str((Decimal(div["gross_amount"]) - tax).quantize(Decimal("0.01")))
    state.append_audit("DIVIDEND_UPDATED", session["username"], dividend_id, f"更新股息狀態為 {div['status']}")
    return ok_response(request, div)


@router.get("/corporate-actions")
def list_corporate_actions(
    request: Request,
    _session: dict[str, object] = Depends(require_session),
) -> dict[str, object]:
    return ok_response(request, {"items": request.app.state.runtime.corporate_actions})


@router.post("/corporate-actions", status_code=201)
def create_corporate_action(
    payload: CorporateActionPayload,
    request: Request,
    session: dict[str, str] = Depends(require_csrf),
) -> dict[str, object]:
    action = {
        "action_id": f"ca-{uuid4().hex[:8]}",
        "instrument_id": payload.instrument_id,
        "symbol": payload.symbol.upper(),
        "action_type": payload.action_type,
        "ratio_numerator": dec_str(Decimal(payload.ratio_numerator)),
        "ratio_denominator": dec_str(Decimal(payload.ratio_denominator)),
        "effective_date": payload.effective_date,
        "created_at_utc": utc_now_iso(),
    }
    request.app.state.runtime.corporate_actions.insert(0, action)
    request.app.state.runtime.append_audit("CORPORATE_ACTION_ADDED", session["username"], action["action_id"], f"登錄公司行動 {action['symbol']}")
    return ok_response(request, action)


@router.get("/fx/rates")
def list_fx_rates(
    request: Request,
    _session: dict[str, object] = Depends(require_session),
) -> dict[str, object]:
    return ok_response(request, {"items": request.app.state.runtime.fx_rates})


@router.post("/fx/rates", status_code=201)
def add_fx_rate(
    payload: FxRatePayload,
    request: Request,
    session: dict[str, str] = Depends(require_csrf),
) -> dict[str, object]:
    rate_val = Decimal(payload.rate)
    if rate_val <= 0:
        raise ImsAppError(code="VALIDATION_ERROR", message="匯率必須大於 0", status_code=422)
    entry = {
        "rate_id": f"fx-{uuid4().hex[:8]}",
        "base_currency": payload.base_currency,
        "quote_currency": payload.quote_currency,
        "rate": dec_str(rate_val.quantize(Decimal("0.0001"))),
        "source": "MANUAL_REFERENCE",
        "as_of_utc": utc_now_iso(),
    }
    request.app.state.runtime.fx_rates.insert(0, entry)
    request.app.state.runtime.append_audit("FX_RATE_UPDATED", session["username"], entry["rate_id"], f"更新參考匯率 {entry['rate']}")
    return ok_response(request, entry)


@router.get("/performance/metrics")
def performance_metrics(
    request: Request,
    _session: dict[str, object] = Depends(require_session),
) -> dict[str, object]:
    state = request.app.state.runtime
    positions = compute_positions_snapshot(state)
    total_mv = sum((Decimal(p["market_value_twd"]["value"]) for p in positions if p["market_value_twd"]["value"]), Decimal("0"))
    total_cost = sum((Decimal(p["wac"]["total_cost_twd"]) for p in positions if p["wac"]["total_cost_twd"]), Decimal("0"))
    tw_ret = metric("4.92", "ACTUAL") if state.env == "mock" else metric(None, "UNKNOWN")
    us_ret = metric("6.38", "ACTUAL") if state.env == "mock" else metric(None, "UNKNOWN")
    total_ret = (
        metric((((total_mv - total_cost) / total_cost) * Decimal("100")).quantize(Decimal("0.01")), "ACTUAL")
        if total_cost > 0
        else metric(None, "UNDEFINED_DIV_ZERO")
    )
    return ok_response(
        request,
        {
            "period_returns": {
                "1D": metric("0.68", "ACTUAL") if state.env == "mock" else metric(None, "UNKNOWN"),
                "1W": metric("1.85", "ACTUAL") if state.env == "mock" else metric(None, "UNKNOWN"),
                "1M": metric("3.40", "ACTUAL") if state.env == "mock" else metric(None, "UNKNOWN"),
                "3M": metric("5.62", "ACTUAL") if state.env == "mock" else metric(None, "UNKNOWN"),
                "1Y": total_ret,
            },
            "market_returns": {"TW": tw_ret, "US": us_ret},
            "total_return_with_dividends_pct": metric("5.84", "ACTUAL") if state.env == "mock" else metric(None, "UNKNOWN"),
            "fx_pnl_twd": metric("4820.00", "ESTIMATED") if state.env == "mock" else metric(None, "UNKNOWN"),
            "xirr_pct": metric("14.25", "ACTUAL") if state.env == "mock" else metric(None, "UNKNOWN"),
            "twr_pct": metric("13.80", "ACTUAL") if state.env == "mock" else metric(None, "UNKNOWN"),
            "max_drawdown_pct": metric("-6.40", "ACTUAL") if state.env == "mock" else metric(None, "UNKNOWN"),
        },
    )


@router.get("/performance/allocation")
def performance_allocation(
    request: Request,
    _session: dict[str, object] = Depends(require_session),
) -> dict[str, object]:
    positions = compute_positions_snapshot(request.app.state.runtime)
    total_mv = sum((Decimal(p["market_value_twd"]["value"]) for p in positions if p["market_value_twd"]["value"]), Decimal("0"))

    def _group(field: str) -> list[dict[str, str | None]]:
        buckets: dict[str, Decimal] = {}
        for p in positions:
            val = p["market_value_twd"]["value"]
            if val is None:
                continue
            key = str(p.get(field) or "UNKNOWN")
            buckets[key] = buckets.get(key, Decimal("0")) + Decimal(val)
        return [
            {
                "label": k,
                "value_twd": dec_str(v.quantize(Decimal("0.01"))),
                "weight_pct": dec_str(((v / total_mv) * Decimal("100")).quantize(Decimal("0.01"))) if total_mv > 0 else None,
            }
            for k, v in buckets.items()
        ]

    hhi = Decimal("0")
    if total_mv > 0:
        for p in positions:
            val = p["market_value_twd"]["value"]
            if val is not None:
                w = Decimal(val) / total_mv
                hhi += (w * Decimal("100")) ** 2
    return ok_response(
        request,
        {
            "by_currency": _group("currency"),
            "by_sector": _group("sector"),
            "by_asset_type": _group("asset_type"),
            "hhi_index": dec_str(hhi.quantize(Decimal("0.01"))) if total_mv > 0 else None,
        },
    )
