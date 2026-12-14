from datetime import datetime, timedelta, timezone
from decimal import Decimal

from ims.application.notifications import (
    RULE_EVENT_TYPES,
    NotificationRuleEngine,
    RuleEvalContext,
    RuleSpec,
)


def test_all_20_event_types_supported() -> None:
    assert len(RULE_EVENT_TYPES) == 20


def test_edge_trigger_rearm_hysteresis_and_stale_quote_block() -> None:
    engine = NotificationRuleEngine()
    now = datetime(2026, 12, 3, 2, 0, 0, tzinfo=timezone.utc)
    rule = RuleSpec(
        rule_id="r1",
        environment="mock",
        event_type="PRICE_ABOVE",
        condition={"target_price": "1000"},
        trigger_mode="EDGE_CROSS",
        rearm_hysteresis_pct=Decimal("1"),  # must drop below 990 to re-arm
    )

    # AC-07: stale quote strictly blocked
    stale_dec = engine.evaluate(
        rule,
        RuleEvalContext("PRICE_ABOVE", now, "q1", symbol="2330", current_price=Decimal("1050"), quote_is_stale=True),
    )
    assert stale_dec.triggered is False and stale_dec.suppressed_reason == "STALE_QUOTE"

    # Fresh quote crosses 1000 -> triggers once and disarms
    d1 = engine.evaluate(rule, RuleEvalContext("PRICE_ABOVE", now, "q2", symbol="2330", current_price=Decimal("1010")))
    assert d1.triggered is True and d1.new_eval_state == "DISARMED"
    assert d1.title is not None and d1.title.startswith("[MOCK]")
    rule.last_eval_state = d1.new_eval_state

    # Still above 1000 -> no spam
    d2 = engine.evaluate(rule, RuleEvalContext("PRICE_ABOVE", now, "q3", symbol="2330", current_price=Decimal("1020")))
    assert d2.triggered is False and d2.new_eval_state == "DISARMED"

    # Drops to 995 (not below hysteresis 990) -> still disarmed
    d3 = engine.evaluate(rule, RuleEvalContext("PRICE_ABOVE", now, "q4", symbol="2330", current_price=Decimal("995")))
    assert d3.triggered is False and d3.new_eval_state == "DISARMED"

    # Drops to 985 (< 990) -> re-arms!
    d4 = engine.evaluate(rule, RuleEvalContext("PRICE_ABOVE", now, "q5", symbol="2330", current_price=Decimal("985")))
    assert d4.triggered is False and d4.new_eval_state == "ARMED"
    rule.last_eval_state = d4.new_eval_state

    # Crosses 1000 again -> triggers again!
    d5 = engine.evaluate(rule, RuleEvalContext("PRICE_ABOVE", now, "q6", symbol="2330", current_price=Decimal("1005")))
    assert d5.triggered is True


def test_cooldown_quiet_hours_and_privacy_masking() -> None:
    engine = NotificationRuleEngine()
    # 16:30 UTC == 00:30 Asia/Taipei (inside 23:00-07:00 quiet hours)
    night_utc = datetime(2026, 12, 3, 16, 30, 0, tzinfo=timezone.utc)

    normal_rule = RuleSpec(
        rule_id="r-quiet",
        environment="mock",
        event_type="BUY_FILLED",
        trigger_mode="IMMEDIATE",
        quiet_hours_start_local="23:00",
        quiet_hours_end_local="07:00",
        bypass_quiet_hours=False,
    )
    ctx = RuleEvalContext(
        "BUY_FILLED",
        night_utc,
        "ex1",
        symbol="2330",
        account_alias="台新主帳戶",
        current_price=Decimal("1000"),
        quantity=Decimal("1000"),
        amount=Decimal("1000000"),
    )
    assert engine.evaluate(normal_rule, ctx).suppressed_reason == "QUIET_HOURS"

    # Critical bypass + Privacy mode hides account, amount, quantity
    priv_rule = RuleSpec(
        rule_id="r-priv",
        environment="mock",
        event_type="BUY_FILLED",
        trigger_mode="IMMEDIATE",
        priority="CRITICAL",
        quiet_hours_start_local="23:00",
        quiet_hours_end_local="07:00",
        bypass_quiet_hours=True,
        privacy_mask=True,
        cooldown_seconds=60,
    )
    dec = engine.evaluate(priv_rule, ctx)
    assert dec.triggered is True and dec.body is not None
    assert "台新主帳戶" not in dec.body
    assert "1000000" not in dec.body
    assert "1000" not in dec.body
    assert dec.title is not None and "[MOCK]" in dec.title

    # Within cooldown -> suppressed
    priv_rule.last_triggered_at_utc = night_utc
    dec_cd = engine.evaluate(
        priv_rule,
        RuleEvalContext("BUY_FILLED", night_utc + timedelta(seconds=30), "ex2", symbol="2330", amount=Decimal("500")),
    )
    assert dec_cd.triggered is False and dec_cd.suppressed_reason == "COOLDOWN"
