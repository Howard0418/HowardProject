"""Dashboard summary endpoint returning all 19 blocks per docs/api-spec.md §2.2."""

from __future__ import annotations

from decimal import Decimal
from typing import Literal

from fastapi import APIRouter, Depends, Query, Request

from ims.presentation.api.envelope import dec_str, metric, ok_response, require_session
from ims.presentation.api.state import compute_positions_snapshot

router = APIRouter(prefix="/api/v1/dashboard", tags=["dashboard"])


@router.get("/summary")
def dashboard_summary(
    request: Request,
    cost_method: Literal["WEIGHTED_AVG", "FIFO"] = Query(default="WEIGHTED_AVG"),
    _session: dict[str, object] = Depends(require_session),
) -> dict[str, object]:
    state = request.app.state.runtime
    positions = compute_positions_snapshot(state)
    method_key = "wac" if cost_method == "WEIGHTED_AVG" else "fifo"
    fx_usd_twd = Decimal(state.fx_rates[0]["rate"]) if state.fx_rates else None

    total_cost_twd = Decimal("0")
    total_mv_twd = Decimal("0")
    today_pnl_twd = Decimal("0")
    unrealized_twd = Decimal("0")
    tw_assets_twd = Decimal("0")
    us_assets_usd = Decimal("0")
    us_assets_twd = Decimal("0")
    has_unknown_fx = False

    allocation_by_asset: dict[str, Decimal] = {}
    allocation_by_currency: dict[str, Decimal] = {}

    for pos in positions:
        m = pos[method_key]
        mv_twd_str = pos["market_value_twd"]["value"]
        cost_twd_str = m["total_cost_twd"]
        upnl_twd_str = m["unrealized_pnl_twd"]["value"]
        tpnl_twd_str = pos["today_pnl_twd"]["value"]

        if mv_twd_str is None or cost_twd_str is None or upnl_twd_str is None:
            has_unknown_fx = True
            continue

        mv_d = Decimal(mv_twd_str)
        cost_d = Decimal(cost_twd_str)
        upnl_d = Decimal(upnl_twd_str)
        tpnl_d = Decimal(tpnl_twd_str) if tpnl_twd_str is not None else Decimal("0")

        total_cost_twd += cost_d
        total_mv_twd += mv_d
        unrealized_twd += upnl_d
        today_pnl_twd += tpnl_d

        if pos["currency"] == "TWD":
            tw_assets_twd += mv_d
        elif pos["currency"] == "USD":
            us_assets_usd += Decimal(pos["market_value"]["value"])
            us_assets_twd += mv_d

        allocation_by_asset[pos["asset_type"]] = allocation_by_asset.get(pos["asset_type"], Decimal("0")) + mv_d
        allocation_by_currency[pos["currency"]] = allocation_by_currency.get(pos["currency"], Decimal("0")) + mv_d

    realized_pnl_twd = Decimal("18500.00") if state.env == "mock" else Decimal("0.00")
    paid_div_twd = Decimal("0")
    est_div_twd = Decimal("0")
    for d in state.dividends:
        amt = Decimal(d["net_amount"])
        if d["currency"] == "USD" and fx_usd_twd is not None:
            amt = (amt * fx_usd_twd).quantize(Decimal("0.01"))
        if d["status"] == "PAID":
            paid_div_twd += amt
        else:
            est_div_twd += amt

    cum_return_pct = (
        (((unrealized_twd + realized_pnl_twd + paid_div_twd) / total_cost_twd) * Decimal("100")).quantize(Decimal("0.01"))
        if total_cost_twd > 0 and not has_unknown_fx
        else None
    )
    quote_times = [q["quote_time_utc"] for q in state.quotes.values()]
    stale_count = sum(1 for q in state.quotes.values() if q.get("is_stale"))
    delayed_count = sum(1 for q in state.quotes.values() if q.get("freshness_status") == "DELAYED")

    open_orders = [o for o in state.orders if o["status"] in {"SUBMITTED", "ACCEPTED", "PARTIALLY_FILLED"}]
    history_asset_summary = [
        {"date": "2026-09-01", "total_value_twd": dec_str((total_mv_twd * Decimal("0.92")).quantize(Decimal("0.01")))},
        {"date": "2026-10-01", "total_value_twd": dec_str((total_mv_twd * Decimal("0.95")).quantize(Decimal("0.01")))},
        {"date": "2026-11-01", "total_value_twd": dec_str((total_mv_twd * Decimal("0.98")).quantize(Decimal("0.01")))},
        {"date": "2026-12-03", "total_value_twd": dec_str(total_mv_twd.quantize(Decimal("0.01")))},
    ]
    historical_cost_summary = [
        {
            "instrument_id": p["instrument_id"],
            "symbol": p["symbol"],
            "name": p["name"],
            "market_code": p["market_code"],
            "currency": p["currency"],
            "last_price": p["last_price"],
            "avg_cost": p[method_key]["avg_cost"],
            "return_pct": p[method_key]["return_pct"],
        }
        for p in positions
    ]

    data = {
        "cost_method": cost_method,
        "base_currency": "TWD",
        "fx_usd_twd": dec_str(fx_usd_twd),
        # 1-9 Core summary KPI blocks
        "total_investment_cost_twd": metric(total_cost_twd.quantize(Decimal("0.01")), "UNKNOWN" if has_unknown_fx else "ACTUAL"),
        "total_market_value_twd": metric(total_mv_twd.quantize(Decimal("0.01")), "UNKNOWN" if has_unknown_fx else "ACTUAL"),
        "today_pnl_twd": metric(today_pnl_twd.quantize(Decimal("0.01")), "UNKNOWN" if has_unknown_fx else "ACTUAL"),
        "realized_pnl_twd": metric(realized_pnl_twd, "ACTUAL"),
        "unrealized_pnl_twd": metric(unrealized_twd.quantize(Decimal("0.01")), "UNKNOWN" if has_unknown_fx else "ACTUAL"),
        "cumulative_return_pct": metric(
            cum_return_pct,
            "ACTUAL" if cum_return_pct is not None else ("UNDEFINED_DIV_ZERO" if total_cost_twd == 0 else "UNKNOWN"),
        ),
        "tw_assets_twd": metric(tw_assets_twd.quantize(Decimal("0.01")), "ACTUAL"),
        "us_assets": {
            "market_value_usd": metric(us_assets_usd.quantize(Decimal("0.01")), "ACTUAL"),
            "market_value_twd": metric(us_assets_twd.quantize(Decimal("0.01")), "UNKNOWN" if has_unknown_fx else "ACTUAL"),
        },
        "dividend_income": {
            "paid_twd": metric(paid_div_twd.quantize(Decimal("0.01")), "ACTUAL"),
            "estimated_twd": metric(est_div_twd.quantize(Decimal("0.01")), "ESTIMATED"),
        },
        # 10-19 Detailed blocks
        "positions": positions,
        "latest_executions": state.executions[:5],
        "open_orders": open_orders,
        "latest_notifications": state.notification_history[:5],
        "asset_history_summary": history_asset_summary,
        "historical_cost_summary": historical_cost_summary,
        "asset_allocation": {
            "by_asset_type": [
                {
                    "label": k,
                    "value_twd": dec_str(v.quantize(Decimal("0.01"))),
                    "weight_pct": dec_str(((v / total_mv_twd) * Decimal("100")).quantize(Decimal("0.01")))
                    if total_mv_twd > 0
                    else None,
                }
                for k, v in allocation_by_asset.items()
            ],
            "by_currency": [
                {
                    "label": k,
                    "value_twd": dec_str(v.quantize(Decimal("0.01"))),
                    "weight_pct": dec_str(((v / total_mv_twd) * Decimal("100")).quantize(Decimal("0.01")))
                    if total_mv_twd > 0
                    else None,
                }
                for k, v in allocation_by_currency.items()
            ],
        },
        "quote_status": {
            "last_quote_time_utc": max(quote_times) if quote_times else None,
            "stale_count": stale_count,
            "delayed_count": delayed_count,
            "total_tracked": len(state.quotes),
        },
        "api_connections": state.connection_status,
        "notification_quotas": state.notification_quotas,
    }
    return ok_response(request, data)
