"""Immutable Domain Entities and Value Objects using exact Decimal."""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from enum import Enum
from typing import Literal

Environment = Literal["mock", "prod"]
OrderSide = Literal["BUY", "SELL"]
OrderStatus = Literal["OPEN", "PARTIALLY_FILLED", "FILLED", "CANCELLED", "REJECTED", "UNCONFIRMED"]
FeeTaxStatus = Literal["ACTUAL", "ESTIMATED", "UNKNOWN"]
FreshnessStatus = Literal["REALTIME", "DELAYED", "END_OF_DAY", "MOCK", "UNKNOWN"]
ExchangeScope = Literal["FULL_MARKET", "PARTIAL_EXCHANGE_IEX", "MOCK", "UNKNOWN"]
MarketSession = Literal["PRE_MARKET", "REGULAR", "POST_MARKET", "CLOSED", "UNKNOWN"]
DeliveryStatus = Literal["SCHEDULED", "SENT", "DELIVERED_CONFIRMED", "FAILED", "SUPPRESSED"]


class ValueStatus(str, Enum):
    ACTUAL = "ACTUAL"
    ESTIMATED = "ESTIMATED"
    UNKNOWN = "UNKNOWN"
    UNDEFINED_DIV_ZERO = "UNDEFINED_DIV_ZERO"


@dataclass(frozen=True)
class ExactResult:
    """Three-state exact financial result propagating UNKNOWN / UNDEFINED_DIV_ZERO safely."""

    value: Decimal | None
    status: ValueStatus
    formula_version: str = "v1.0"
    reason: str | None = None

    @classmethod
    def actual(cls, value: Decimal, formula_version: str = "v1.0") -> ExactResult:
        return cls(value=value, status=ValueStatus.ACTUAL, formula_version=formula_version)

    @classmethod
    def estimated(cls, value: Decimal, formula_version: str = "v1.0") -> ExactResult:
        return cls(value=value, status=ValueStatus.ESTIMATED, formula_version=formula_version)

    @classmethod
    def unknown(cls, reason: str, formula_version: str = "v1.0") -> ExactResult:
        return cls(value=None, status=ValueStatus.UNKNOWN, formula_version=formula_version, reason=reason)

    @classmethod
    def div_zero(cls, reason: str, formula_version: str = "v1.0") -> ExactResult:
        return cls(value=None, status=ValueStatus.UNDEFINED_DIV_ZERO, formula_version=formula_version, reason=reason)


@dataclass(frozen=True)
class OrderSnapshot:
    environment: Environment
    account_id: str
    market_code: str
    symbol: str
    source: str
    external_order_id: str
    side: OrderSide
    order_price: Decimal | None
    order_quantity: Decimal
    filled_quantity: Decimal
    avg_filled_price: Decimal | None
    currency: str
    status: OrderStatus
    trade_date: str
    ordered_at_utc: str
    received_at_utc: str
    reason: str | None = None


@dataclass(frozen=True)
class ExecutionEvent:
    environment: Environment
    account_id: str
    market_code: str
    symbol: str
    source: str
    external_execution_id: str
    side: OrderSide
    price: Decimal
    quantity: Decimal
    gross_amount: Decimal
    fee_amount: Decimal | None
    fee_status: FeeTaxStatus
    tax_amount: Decimal | None
    tax_status: FeeTaxStatus
    currency: str
    trade_date: str
    executed_at_utc: str
    received_at_utc: str
    external_order_id: str | None = None
    settlement_date: str | None = None


@dataclass(frozen=True)
class BrokerPositionSnapshot:
    environment: Environment
    account_id: str
    market_code: str
    symbol: str
    source: str
    quantity: Decimal
    available_quantity: Decimal | None
    broker_avg_cost: Decimal | None
    currency: str
    as_of_utc: str


@dataclass(frozen=True)
class QuoteSnapshot:
    environment: Environment
    market_code: str
    symbol: str
    source: str
    exchange_scope: ExchangeScope
    currency: str
    last_price: Decimal | None
    open_price: Decimal | None
    high_price: Decimal | None
    low_price: Decimal | None
    prev_close_price: Decimal | None
    change_amount: Decimal | None
    change_pct: Decimal | None
    volume: Decimal | None
    freshness_status: FreshnessStatus
    delay_seconds: int | None
    market_session: MarketSession
    trade_date: str | None
    quote_time_utc: str | None
    received_at_utc: str


@dataclass(frozen=True)
class HistoricalBar:
    market_code: str
    symbol: str
    timeframe: str
    trade_date: str
    open_price: Decimal | None
    high_price: Decimal | None
    low_price: Decimal | None
    close_price: Decimal
    volume: Decimal | None
    currency: str
    source: str
    received_at_utc: str


@dataclass(frozen=True)
class ExchangeRateSnapshot:
    base_currency: str
    quote_currency: str
    rate: Decimal
    rate_type: Literal["SPOT", "REFERENCE", "MANUAL", "MOCK"]
    source: str
    rate_date: str
    observed_at_utc: str
    received_at_utc: str


@dataclass(frozen=True)
class CorporateActionInput:
    environment: Environment
    market_code: str
    symbol: str
    action_type: Literal["SPLIT", "REVERSE_SPLIT", "STOCK_DIVIDEND", "CAPITAL_REDUCTION", "MERGER"]
    effective_date: str
    ratio_numerator: Decimal
    ratio_denominator: Decimal
    source: str


@dataclass(frozen=True)
class NotificationMessage:
    delivery_id: str
    environment: Environment
    channel_code: str
    title: str
    body: str
    priority: Literal["LOW", "NORMAL", "HIGH", "CRITICAL"]
    is_privacy_masked: bool


@dataclass(frozen=True)
class DeliveryResult:
    status: DeliveryStatus
    external_message_id: str | None = None
    error_code: str | None = None
    error_message: str | None = None
    retryable: bool = False
