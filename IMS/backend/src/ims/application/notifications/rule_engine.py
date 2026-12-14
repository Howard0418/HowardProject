"""MOD-18 Part 1: 20-Rule Notification Engine (Edge-Trigger, Cooldown, Quiet Hours, Stale Guard & Privacy)."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, time, timezone
from decimal import Decimal
from typing import Any, Literal
from zoneinfo import ZoneInfo

RULE_EVENT_TYPES: frozenset[str] = frozenset(
    {
        "BUY_FILLED",
        "SELL_FILLED",
        "PARTIAL_FILLED",
        "ORDER_CANCELLED",
        "ORDER_REJECTED",
        "PRICE_ABOVE",
        "PRICE_BELOW",
        "PRICE_CROSS_ABOVE_AVG_COST",
        "PRICE_CROSS_BELOW_AVG_COST",
        "PROFIT_PCT_REACHED",
        "LOSS_PCT_REACHED",
        "DAILY_CHANGE_ANOMALY",
        "PORTFOLIO_PNL_AMOUNT_REACHED",
        "EX_DIVIDEND_REMINDER",
        "DIVIDEND_PAYMENT_REMINDER",
        "API_CONNECTION_LOST",
        "QUOTE_STALE",
        "DATA_SYNC_FAILED",
        "DAILY_SUMMARY",
        "WEEKLY_SUMMARY",
    }
)

STALE_BLOCKED_EVENT_TYPES: frozenset[str] = frozenset(
    {
        "PRICE_ABOVE",
        "PRICE_BELOW",
        "PRICE_CROSS_ABOVE_AVG_COST",
        "PRICE_CROSS_BELOW_AVG_COST",
        "PROFIT_PCT_REACHED",
        "LOSS_PCT_REACHED",
        "DAILY_CHANGE_ANOMALY",
        "PORTFOLIO_PNL_AMOUNT_REACHED",
    }
)


@dataclass
class RuleSpec:
    rule_id: str
    environment: Literal["mock", "prod"]
    event_type: str
    condition: dict[str, Any] = field(default_factory=dict)
    trigger_mode: Literal["IMMEDIATE", "EDGE_CROSS", "SCHEDULED"] = "EDGE_CROSS"
    last_eval_state: str | None = None
    rearm_hysteresis_pct: Decimal = Decimal("0")
    cooldown_seconds: int = 0
    last_triggered_at_utc: datetime | None = None
    priority: Literal["LOW", "NORMAL", "HIGH", "CRITICAL"] = "NORMAL"
    quiet_hours_start_local: str | None = None
    quiet_hours_end_local: str | None = None
    bypass_quiet_hours: bool = False
    privacy_mask: bool = False
    display_timezone: str = "Asia/Taipei"
    is_enabled: bool = True


@dataclass(frozen=True)
class RuleEvalContext:
    event_type: str
    now_utc: datetime
    event_unique_id: str
    symbol: str | None = None
    account_alias: str | None = None
    current_price: Decimal | None = None
    avg_cost: Decimal | None = None
    return_pct: Decimal | None = None
    daily_change_pct: Decimal | None = None
    portfolio_pnl_amount: Decimal | None = None
    quantity: Decimal | None = None
    amount: Decimal | None = None
    currency: str = "TWD"
    quote_is_stale: bool = False
    days_until_event: int | None = None
    consecutive_failures: int = 0
    metric_is_unknown: bool = False


@dataclass(frozen=True)
class RuleEvalDecision:
    triggered: bool
    suppressed_reason: str | None = None
    new_eval_state: str | None = None
    dedup_key: str | None = None
    title: str | None = None
    body: str | None = None


def _is_in_quiet_hours(now_utc: datetime, start_hhmm: str | None, end_hhmm: str | None, tz_name: str) -> bool:
    if not start_hhmm or not end_hhmm:
        return False
    sh, sm = (int(x) for x in start_hhmm.split(":"))
    eh, em = (int(x) for x in end_hhmm.split(":"))
    start_t = time(sh, sm)
    end_t = time(eh, em)
    local_t = now_utc.astimezone(ZoneInfo(tz_name)).time()
    if start_t <= end_t:
        return start_t <= local_t < end_t
    # Cross-midnight (e.g. 23:00 -> 07:00)
    return local_t >= start_t or local_t < end_t


def _to_dec(val: Any) -> Decimal | None:
    if val is None:
        return None
    if isinstance(val, Decimal):
        return val
    return Decimal(str(val))


def format_notification_content(
    *,
    environment: Literal["mock", "prod"],
    event_type: str,
    context: RuleEvalContext,
    privacy_mask: bool,
) -> tuple[str, str]:
    """Generate zh-TW notification title/body with strict privacy masking and mandatory [MOCK] prefix."""
    prefix = "[MOCK] [IMS]" if environment == "mock" else "[IMS]"
    sym = context.symbol or "投資組合"

    if privacy_mask:
        title = f"{prefix} {sym} 事件通知 ({event_type})"
        body = f"{sym} 已觸發 {event_type} 通知條件，帳戶與金額細節已隱藏，請登入 IMS 查看。"
        return title, body

    if event_type in {"BUY_FILLED", "SELL_FILLED", "PARTIAL_FILLED"}:
        action = "買進成交" if event_type == "BUY_FILLED" else ("賣出成交" if event_type == "SELL_FILLED" else "部分成交")
        qty_s = format(context.quantity, "f") if context.quantity is not None else "UNKNOWN"
        price_s = format(context.current_price, "f") if context.current_price is not None else "UNKNOWN"
        amt_s = format(context.amount, "f") if context.amount is not None else "UNKNOWN"
        acct = context.account_alias or "預設帳戶"
        title = f"{prefix} {action} {sym}"
        body = f"{action} {sym} {qty_s} 股 @ {price_s} {context.currency}，金額 {amt_s} {context.currency}（帳戶：{acct}）"
        return title, body

    title = f"{prefix} {sym} 觸發 {event_type}"
    price_part = f"現價 {format(context.current_price, 'f')} {context.currency}" if context.current_price is not None else ""
    ret_part = f"報酬率 {format(context.return_pct, 'f')}%" if context.return_pct is not None else ""
    details = "，".join(p for p in (price_part, ret_part) if p) or "詳情請查看 IMS"
    return title, f"{sym} 已達成自訂通知條件（{event_type}）：{details}"


class NotificationRuleEngine:
    """Evaluates all 20 rule types with edge-triggering, stale-quote blocking, cooldown & quiet hours."""

    def _condition_met(self, rule: RuleSpec, ctx: RuleEvalContext) -> tuple[bool, bool]:
        """Returns (condition_met, can_rearm)."""
        et = rule.event_type
        cond = rule.condition

        if et in {"BUY_FILLED", "SELL_FILLED", "PARTIAL_FILLED"}:
            min_amt = _to_dec(cond.get("min_amount")) or Decimal("0")
            amt = ctx.amount if ctx.amount is not None else Decimal("0")
            return (amt >= min_amt, True)

        if et in {"ORDER_CANCELLED", "ORDER_REJECTED", "API_CONNECTION_LOST", "QUOTE_STALE", "DAILY_SUMMARY", "WEEKLY_SUMMARY"}:
            return (True, True)

        if et == "DATA_SYNC_FAILED":
            min_fail = int(cond.get("consecutive_failures", 1))
            return (ctx.consecutive_failures >= min_fail, ctx.consecutive_failures == 0)

        if et in {"EX_DIVIDEND_REMINDER", "DIVIDEND_PAYMENT_REMINDER"}:
            days_allowed = [int(d) for d in cond.get("days_before", [0])]
            return (ctx.days_until_event in days_allowed, True)

        if ctx.metric_is_unknown:
            return (False, False)

        hyst = rule.rearm_hysteresis_pct / Decimal("100")

        if et == "PRICE_ABOVE":
            target = _to_dec(cond.get("target_price"))
            if target is None or ctx.current_price is None:
                return (False, False)
            return (ctx.current_price >= target, ctx.current_price < target * (Decimal("1") - hyst))

        if et == "PRICE_BELOW":
            target = _to_dec(cond.get("target_price"))
            if target is None or ctx.current_price is None:
                return (False, False)
            return (ctx.current_price <= target, ctx.current_price > target * (Decimal("1") + hyst))

        if et == "PRICE_CROSS_ABOVE_AVG_COST":
            if ctx.current_price is None or ctx.avg_cost is None or ctx.avg_cost <= 0:
                return (False, False)
            buf = (_to_dec(cond.get("buffer_pct")) or Decimal("0")) / Decimal("100")
            threshold = ctx.avg_cost * (Decimal("1") + buf)
            return (ctx.current_price >= threshold, ctx.current_price < threshold * (Decimal("1") - hyst))

        if et == "PRICE_CROSS_BELOW_AVG_COST":
            if ctx.current_price is None or ctx.avg_cost is None or ctx.avg_cost <= 0:
                return (False, False)
            buf = (_to_dec(cond.get("buffer_pct")) or Decimal("0")) / Decimal("100")
            threshold = ctx.avg_cost * (Decimal("1") - buf)
            return (ctx.current_price <= threshold, ctx.current_price > threshold * (Decimal("1") + hyst))

        if et == "PROFIT_PCT_REACHED":
            target = _to_dec(cond.get("target_return_pct"))
            if target is None or ctx.return_pct is None:
                return (False, False)
            return (ctx.return_pct >= target, ctx.return_pct < target - rule.rearm_hysteresis_pct)

        if et == "LOSS_PCT_REACHED":
            target = _to_dec(cond.get("target_return_pct"))
            if target is None or ctx.return_pct is None:
                return (False, False)
            return (ctx.return_pct <= target, ctx.return_pct > target + rule.rearm_hysteresis_pct)

        if et == "DAILY_CHANGE_ANOMALY":
            limit = _to_dec(cond.get("abs_change_pct"))
            if limit is None or ctx.daily_change_pct is None:
                return (False, False)
            return (abs(ctx.daily_change_pct) >= limit, abs(ctx.daily_change_pct) < limit - rule.rearm_hysteresis_pct)

        if et == "PORTFOLIO_PNL_AMOUNT_REACHED":
            threshold = _to_dec(cond.get("threshold"))
            direction = str(cond.get("direction", "ABOVE")).upper()
            if threshold is None or ctx.portfolio_pnl_amount is None:
                return (False, False)
            if direction == "BELOW":
                return (ctx.portfolio_pnl_amount <= threshold, ctx.portfolio_pnl_amount > threshold)
            return (ctx.portfolio_pnl_amount >= threshold, ctx.portfolio_pnl_amount < threshold)

        return (False, False)

    def evaluate(self, rule: RuleSpec, ctx: RuleEvalContext) -> RuleEvalDecision:
        if not rule.is_enabled or rule.event_type != ctx.event_type:
            return RuleEvalDecision(triggered=False)
        if rule.event_type not in RULE_EVENT_TYPES:
            raise ValueError(f"Unsupported event_type: {rule.event_type}")

        # AC-07: Stale quotes strictly block price & P&L alerts
        if ctx.quote_is_stale and rule.event_type in STALE_BLOCKED_EVENT_TYPES:
            return RuleEvalDecision(
                triggered=False,
                suppressed_reason="STALE_QUOTE",
                new_eval_state=rule.last_eval_state,
            )

        met, can_rearm = self._condition_met(rule, ctx)

        # Edge-trigger state machine
        state = rule.last_eval_state or "ARMED"
        if rule.trigger_mode == "EDGE_CROSS":
            if state == "DISARMED":
                if can_rearm:
                    return RuleEvalDecision(triggered=False, new_eval_state="ARMED")
                return RuleEvalDecision(triggered=False, new_eval_state="DISARMED")
            if not met:
                return RuleEvalDecision(triggered=False, new_eval_state="ARMED")
        else:
            if not met:
                return RuleEvalDecision(triggered=False, new_eval_state=state)

        # Cooldown check
        if rule.cooldown_seconds > 0 and rule.last_triggered_at_utc is not None:
            elapsed = (ctx.now_utc - rule.last_triggered_at_utc).total_seconds()
            if elapsed < rule.cooldown_seconds:
                return RuleEvalDecision(
                    triggered=False,
                    suppressed_reason="COOLDOWN",
                    new_eval_state=state,
                )

        # Quiet hours check (respecting bypass_quiet_hours)
        in_quiet = _is_in_quiet_hours(
            ctx.now_utc,
            rule.quiet_hours_start_local,
            rule.quiet_hours_end_local,
            rule.display_timezone,
        )
        if in_quiet and not rule.bypass_quiet_hours:
            return RuleEvalDecision(
                triggered=False,
                suppressed_reason="QUIET_HOURS",
                new_eval_state="DISARMED" if rule.trigger_mode == "EDGE_CROSS" else state,
            )

        title, body = format_notification_content(
            environment=rule.environment,
            event_type=rule.event_type,
            context=ctx,
            privacy_mask=rule.privacy_mask,
        )
        dedup_key = f"{rule.event_type}:{rule.rule_id}:{ctx.event_unique_id}"
        next_state = "DISARMED" if rule.trigger_mode == "EDGE_CROSS" else state
        return RuleEvalDecision(
            triggered=True,
            new_eval_state=next_state,
            dedup_key=dedup_key,
            title=title,
            body=body,
        )
