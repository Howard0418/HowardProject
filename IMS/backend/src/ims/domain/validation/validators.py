"""MOD-01 Pure Domain Data Validators enforcing Decimal precision, UTC, and UNKNOWN preservation."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import datetime
from decimal import Decimal, InvalidOperation
from typing import Any, Generic, TypeVar

from ims.domain.models.core import (
    CorporateActionInput,
    ExecutionEvent,
    OrderSnapshot,
    QuoteSnapshot,
)

T = TypeVar("T")

_VALID_ENVS = {"mock", "prod"}
_VALID_SIDES = {"BUY", "SELL"}
_VALID_ORDER_STATUSES = {"OPEN", "PARTIALLY_FILLED", "FILLED", "CANCELLED", "REJECTED", "UNCONFIRMED"}
_VALID_FEE_STATUSES = {"ACTUAL", "ESTIMATED", "UNKNOWN"}
_VALID_FRESHNESS = {"REALTIME", "DELAYED", "END_OF_DAY", "MOCK", "UNKNOWN"}
_VALID_SCOPES = {"FULL_MARKET", "PARTIAL_EXCHANGE_IEX", "MOCK", "UNKNOWN"}
_VALID_SESSIONS = {"PRE_MARKET", "REGULAR", "POST_MARKET", "CLOSED", "UNKNOWN"}
_VALID_CORP_ACTIONS = {"SPLIT", "REVERSE_SPLIT", "STOCK_DIVIDEND", "CAPITAL_REDUCTION", "MERGER"}
_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
_CURRENCY_RE = re.compile(r"^[A-Z]{3}$")


@dataclass(frozen=True)
class ValidationIssue:
    field: str
    code: str
    message: str


@dataclass(frozen=True)
class ValidationResult(Generic[T]):
    ok: bool
    data: T | None = None
    issues: list[ValidationIssue] = field(default_factory=list)


def parse_exact_decimal(raw: Any, field_name: str, *, allow_none: bool = False) -> tuple[Decimal | None, ValidationIssue | None]:
    """Strictly parse Decimal from Decimal/int/str; reject float/bool/NaN/Inf."""
    if raw is None:
        if allow_none:
            return None, None
        return None, ValidationIssue(field_name, "REQUIRED", f"{field_name} 不可為空")
    if isinstance(raw, bool) or isinstance(raw, float):
        return None, ValidationIssue(field_name, "FLOAT_FORBIDDEN", f"{field_name} 禁止使用浮點數或布林值")
    if isinstance(raw, Decimal):
        dec = raw
    elif isinstance(raw, int):
        dec = Decimal(raw)
    elif isinstance(raw, str):
        cleaned = raw.strip()
        if not cleaned or "," in cleaned:
            return None, ValidationIssue(field_name, "INVALID_FORMAT", f"{field_name} 格式不合法")
        try:
            dec = Decimal(cleaned)
        except InvalidOperation:
            return None, ValidationIssue(field_name, "INVALID_DECIMAL", f"{field_name} 無法解析為精確數值")
    else:
        return None, ValidationIssue(field_name, "INVALID_TYPE", f"{field_name} 型別不支援")

    if not dec.is_finite():
        return None, ValidationIssue(field_name, "NON_FINITE", f"{field_name} 不可為 NaN 或 Infinity")
    return dec, None


def _is_valid_utc_iso(ts: Any) -> bool:
    if not isinstance(ts, str) or not ts.endswith("Z"):
        return False
    try:
        datetime.fromisoformat(ts.replace("Z", "+00:00"))
        return True
    except ValueError:
        return False


def _is_valid_date(val: Any) -> bool:
    if not isinstance(val, str) or not _DATE_RE.match(val):
        return False
    try:
        datetime.strptime(val, "%Y-%m-%d")
        return True
    except ValueError:
        return False


def validate_execution(payload: dict[str, Any]) -> ValidationResult[ExecutionEvent]:
    issues: list[ValidationIssue] = []

    env = payload.get("environment")
    if env not in _VALID_ENVS:
        issues.append(ValidationIssue("environment", "INVALID_ENV", "environment 必須為 mock 或 prod"))

    side = payload.get("side")
    if side not in _VALID_SIDES:
        issues.append(ValidationIssue("side", "INVALID_SIDE", "side 必須為 BUY 或 SELL"))

    currency = payload.get("currency")
    if not isinstance(currency, str) or not _CURRENCY_RE.match(currency):
        issues.append(ValidationIssue("currency", "INVALID_CURRENCY", "currency 必須為 3 碼大寫幣別代碼"))

    price, err = parse_exact_decimal(payload.get("price"), "price")
    if err:
        issues.append(err)
    elif price is not None and price <= 0:
        issues.append(ValidationIssue("price", "NON_POSITIVE", "price 必須大於 0"))

    qty, err = parse_exact_decimal(payload.get("quantity"), "quantity")
    if err:
        issues.append(err)
    elif qty is not None and qty <= 0:
        issues.append(ValidationIssue("quantity", "NON_POSITIVE", "quantity 必須大於 0"))

    # Fee & Tax preserve None as UNKNOWN — NEVER default missing fee/tax to 0!
    fee, err = parse_exact_decimal(payload.get("fee_amount"), "fee_amount", allow_none=True)
    if err:
        issues.append(err)
    elif fee is not None and fee < 0:
        issues.append(ValidationIssue("fee_amount", "NEGATIVE", "fee_amount 不可小於 0"))

    fee_status = payload.get("fee_status") or ("UNKNOWN" if fee is None else "ACTUAL")
    if fee_status not in _VALID_FEE_STATUSES:
        issues.append(ValidationIssue("fee_status", "INVALID_STATUS", "fee_status 不合法"))
    if fee is None and fee_status != "UNKNOWN":
        issues.append(ValidationIssue("fee_status", "STATUS_MISMATCH", "缺手續費時 fee_status 必須為 UNKNOWN"))

    tax, err = parse_exact_decimal(payload.get("tax_amount"), "tax_amount", allow_none=True)
    if err:
        issues.append(err)
    elif tax is not None and tax < 0:
        issues.append(ValidationIssue("tax_amount", "NEGATIVE", "tax_amount 不可小於 0"))

    tax_status = payload.get("tax_status") or ("UNKNOWN" if tax is None else "ACTUAL")
    if tax_status not in _VALID_FEE_STATUSES:
        issues.append(ValidationIssue("tax_status", "INVALID_STATUS", "tax_status 不合法"))
    if tax is None and tax_status != "UNKNOWN":
        issues.append(ValidationIssue("tax_status", "STATUS_MISMATCH", "缺交易稅時 tax_status 必須為 UNKNOWN"))

    for req_str in ("account_id", "market_code", "symbol", "source", "external_execution_id"):
        if not isinstance(payload.get(req_str), str) or not payload[req_str].strip():
            issues.append(ValidationIssue(req_str, "REQUIRED", f"{req_str} 不可為空"))

    if not _is_valid_date(payload.get("trade_date")):
        issues.append(ValidationIssue("trade_date", "INVALID_DATE", "trade_date 必須為 YYYY-MM-DD"))
    if payload.get("settlement_date") is not None and not _is_valid_date(payload.get("settlement_date")):
        issues.append(ValidationIssue("settlement_date", "INVALID_DATE", "settlement_date 必須為 YYYY-MM-DD"))
    if not _is_valid_utc_iso(payload.get("executed_at_utc")):
        issues.append(ValidationIssue("executed_at_utc", "INVALID_UTC", "executed_at_utc 必須為 UTC ISO 8601 (Z)"))
    if not _is_valid_utc_iso(payload.get("received_at_utc")):
        issues.append(ValidationIssue("received_at_utc", "INVALID_UTC", "received_at_utc 必須為 UTC ISO 8601 (Z)"))

    if issues:
        return ValidationResult(ok=False, issues=issues)

    assert price is not None and qty is not None
    gross = price * qty
    return ValidationResult(
        ok=True,
        data=ExecutionEvent(
            environment=env,
            account_id=payload["account_id"].strip(),
            market_code=payload["market_code"].strip(),
            symbol=payload["symbol"].strip(),
            source=payload["source"].strip(),
            external_execution_id=payload["external_execution_id"].strip(),
            side=side,
            price=price,
            quantity=qty,
            gross_amount=gross,
            fee_amount=fee,
            fee_status=fee_status,
            tax_amount=tax,
            tax_status=tax_status,
            currency=currency,
            trade_date=payload["trade_date"],
            executed_at_utc=payload["executed_at_utc"],
            received_at_utc=payload["received_at_utc"],
            external_order_id=payload.get("external_order_id"),
            settlement_date=payload.get("settlement_date"),
        ),
    )


def validate_order(payload: dict[str, Any]) -> ValidationResult[OrderSnapshot]:
    issues: list[ValidationIssue] = []

    env = payload.get("environment")
    if env not in _VALID_ENVS:
        issues.append(ValidationIssue("environment", "INVALID_ENV", "environment 必須為 mock 或 prod"))
    side = payload.get("side")
    if side not in _VALID_SIDES:
        issues.append(ValidationIssue("side", "INVALID_SIDE", "side 必須為 BUY 或 SELL"))
    raw_status = payload.get("status", "UNCONFIRMED")
    status = raw_status if raw_status in _VALID_ORDER_STATUSES else "UNCONFIRMED"

    currency = payload.get("currency")
    if not isinstance(currency, str) or not _CURRENCY_RE.match(currency):
        issues.append(ValidationIssue("currency", "INVALID_CURRENCY", "currency 必須為 3 碼大寫幣別代碼"))

    order_price, err = parse_exact_decimal(payload.get("order_price"), "order_price", allow_none=True)
    if err:
        issues.append(err)
    elif order_price is not None and order_price <= 0:
        issues.append(ValidationIssue("order_price", "NON_POSITIVE", "order_price 必須大於 0"))

    order_qty, err = parse_exact_decimal(payload.get("order_quantity"), "order_quantity")
    if err:
        issues.append(err)
    elif order_qty is not None and order_qty <= 0:
        issues.append(ValidationIssue("order_quantity", "NON_POSITIVE", "order_quantity 必須大於 0"))

    filled_qty, err = parse_exact_decimal(payload.get("filled_quantity", Decimal("0")), "filled_quantity")
    if err:
        issues.append(err)
    elif filled_qty is not None and filled_qty < 0:
        issues.append(ValidationIssue("filled_quantity", "NEGATIVE", "filled_quantity 不可小於 0"))

    avg_price, err = parse_exact_decimal(payload.get("avg_filled_price"), "avg_filled_price", allow_none=True)
    if err:
        issues.append(err)

    for req_str in ("account_id", "market_code", "symbol", "source", "external_order_id"):
        if not isinstance(payload.get(req_str), str) or not payload[req_str].strip():
            issues.append(ValidationIssue(req_str, "REQUIRED", f"{req_str} 不可為空"))

    if not _is_valid_date(payload.get("trade_date")):
        issues.append(ValidationIssue("trade_date", "INVALID_DATE", "trade_date 必須為 YYYY-MM-DD"))
    if not _is_valid_utc_iso(payload.get("ordered_at_utc")):
        issues.append(ValidationIssue("ordered_at_utc", "INVALID_UTC", "ordered_at_utc 必須為 UTC ISO 8601 (Z)"))
    if not _is_valid_utc_iso(payload.get("received_at_utc")):
        issues.append(ValidationIssue("received_at_utc", "INVALID_UTC", "received_at_utc 必須為 UTC ISO 8601 (Z)"))

    if issues:
        return ValidationResult(ok=False, issues=issues)

    assert order_qty is not None and filled_qty is not None
    return ValidationResult(
        ok=True,
        data=OrderSnapshot(
            environment=env,
            account_id=payload["account_id"].strip(),
            market_code=payload["market_code"].strip(),
            symbol=payload["symbol"].strip(),
            source=payload["source"].strip(),
            external_order_id=payload["external_order_id"].strip(),
            side=side,
            order_price=order_price,
            order_quantity=order_qty,
            filled_quantity=filled_qty,
            avg_filled_price=avg_price,
            currency=currency,
            status=status,
            trade_date=payload["trade_date"],
            ordered_at_utc=payload["ordered_at_utc"],
            received_at_utc=payload["received_at_utc"],
            reason=payload.get("reason"),
        ),
    )


def validate_quote(payload: dict[str, Any]) -> ValidationResult[QuoteSnapshot]:
    issues: list[ValidationIssue] = []

    env = payload.get("environment")
    if env not in _VALID_ENVS:
        issues.append(ValidationIssue("environment", "INVALID_ENV", "environment 必須為 mock 或 prod"))

    for req_str in ("market_code", "symbol", "source"):
        if not isinstance(payload.get(req_str), str) or not payload[req_str].strip():
            issues.append(ValidationIssue(req_str, "REQUIRED", f"{req_str} 不可為空"))

    currency = payload.get("currency")
    if not isinstance(currency, str) or not _CURRENCY_RE.match(currency):
        issues.append(ValidationIssue("currency", "INVALID_CURRENCY", "currency 必須為 3 碼大寫幣別代碼"))

    freshness = payload.get("freshness_status", "UNKNOWN")
    if freshness not in _VALID_FRESHNESS:
        issues.append(ValidationIssue("freshness_status", "INVALID_STATUS", "freshness_status 不合法"))
    scope = payload.get("exchange_scope", "UNKNOWN")
    if scope not in _VALID_SCOPES:
        issues.append(ValidationIssue("exchange_scope", "INVALID_SCOPE", "exchange_scope 不合法"))
    session = payload.get("market_session", "UNKNOWN")
    if session not in _VALID_SESSIONS:
        issues.append(ValidationIssue("market_session", "INVALID_SESSION", "market_session 不合法"))

    # Transparency guard: Mock environment quotes can NEVER be labeled REALTIME or FULL_MARKET.
    if env == "mock" and freshness == "REALTIME":
        issues.append(ValidationIssue("freshness_status", "MOCK_MISLABELED", "模擬環境行情禁止標示為 REALTIME"))

    parsed_nums: dict[str, Decimal | None] = {}
    for num_field in (
        "last_price",
        "open_price",
        "high_price",
        "low_price",
        "prev_close_price",
        "change_amount",
        "change_pct",
        "volume",
    ):
        val, err = parse_exact_decimal(payload.get(num_field), num_field, allow_none=True)
        if err:
            issues.append(err)
        elif num_field in {"last_price", "open_price", "high_price", "low_price", "prev_close_price"} and val is not None and val < 0:
            issues.append(ValidationIssue(num_field, "NEGATIVE", f"{num_field} 不可小於 0"))
        elif num_field == "volume" and val is not None and val < 0:
            issues.append(ValidationIssue("volume", "NEGATIVE", "volume 不可小於 0"))
        parsed_nums[num_field] = val

    if not _is_valid_utc_iso(payload.get("received_at_utc")):
        issues.append(ValidationIssue("received_at_utc", "INVALID_UTC", "received_at_utc 必須為 UTC ISO 8601 (Z)"))
    if payload.get("quote_time_utc") is not None and not _is_valid_utc_iso(payload.get("quote_time_utc")):
        issues.append(ValidationIssue("quote_time_utc", "INVALID_UTC", "quote_time_utc 必須為 UTC ISO 8601 (Z)"))

    if issues:
        return ValidationResult(ok=False, issues=issues)

    return ValidationResult(
        ok=True,
        data=QuoteSnapshot(
            environment=env,
            market_code=payload["market_code"].strip(),
            symbol=payload["symbol"].strip(),
            source=payload["source"].strip(),
            exchange_scope=scope,
            currency=currency,
            last_price=parsed_nums["last_price"],
            open_price=parsed_nums["open_price"],
            high_price=parsed_nums["high_price"],
            low_price=parsed_nums["low_price"],
            prev_close_price=parsed_nums["prev_close_price"],
            change_amount=parsed_nums["change_amount"],
            change_pct=parsed_nums["change_pct"],
            volume=parsed_nums["volume"],
            freshness_status=freshness,
            delay_seconds=payload.get("delay_seconds"),
            market_session=session,
            trade_date=payload.get("trade_date"),
            quote_time_utc=payload.get("quote_time_utc"),
            received_at_utc=payload["received_at_utc"],
        ),
    )


def validate_corporate_action(payload: dict[str, Any]) -> ValidationResult[CorporateActionInput]:
    issues: list[ValidationIssue] = []

    env = payload.get("environment")
    if env not in _VALID_ENVS:
        issues.append(ValidationIssue("environment", "INVALID_ENV", "environment 必須為 mock 或 prod"))
    action_type = payload.get("action_type")
    if action_type not in _VALID_CORP_ACTIONS:
        issues.append(ValidationIssue("action_type", "INVALID_TYPE", "action_type 不合法"))
    if not _is_valid_date(payload.get("effective_date")):
        issues.append(ValidationIssue("effective_date", "INVALID_DATE", "effective_date 必須為 YYYY-MM-DD"))

    num, err = parse_exact_decimal(payload.get("ratio_numerator"), "ratio_numerator")
    if err:
        issues.append(err)
    elif num is not None and num <= 0:
        issues.append(ValidationIssue("ratio_numerator", "NON_POSITIVE", "ratio_numerator 必須大於 0"))

    den, err = parse_exact_decimal(payload.get("ratio_denominator"), "ratio_denominator")
    if err:
        issues.append(err)
    elif den is not None and den <= 0:
        issues.append(ValidationIssue("ratio_denominator", "NON_POSITIVE", "ratio_denominator 必須大於 0"))

    for req_str in ("market_code", "symbol", "source"):
        if not isinstance(payload.get(req_str), str) or not payload[req_str].strip():
            issues.append(ValidationIssue(req_str, "REQUIRED", f"{req_str} 不可為空"))

    if issues:
        return ValidationResult(ok=False, issues=issues)

    assert num is not None and den is not None
    return ValidationResult(
        ok=True,
        data=CorporateActionInput(
            environment=env,
            market_code=payload["market_code"].strip(),
            symbol=payload["symbol"].strip(),
            action_type=action_type,
            effective_date=payload["effective_date"],
            ratio_numerator=num,
            ratio_denominator=den,
            source=payload["source"].strip(),
        ),
    )
