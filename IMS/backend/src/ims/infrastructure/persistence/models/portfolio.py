"""Lots, FIFO, Weighted Average, Positions, Quotes, FX, Dividends, Actions & Performance (12 tables)."""

from __future__ import annotations

from decimal import Decimal

from sqlalchemy import CheckConstraint, ForeignKey, Index, Integer, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from ims.infrastructure.persistence.database import Base
from ims.infrastructure.persistence.types import ExactDecimal


class TaxLotModel(Base):
    __tablename__ = "tax_lots"
    __table_args__ = (
        CheckConstraint("environment IN ('mock', 'prod')", name="tax_lots_env"),
        CheckConstraint("is_closed IN (0, 1)", name="tax_lots_closed"),
        UniqueConstraint("open_transaction_id", name="uq_tax_lots_tx"),
        Index("ix_tax_lots_fifo_open", "account_id", "instrument_id", "is_closed", "acquired_at_utc"),
    )

    id: Mapped[str] = mapped_column(Text, primary_key=True)
    environment: Mapped[str] = mapped_column(Text, nullable=False)
    account_id: Mapped[str] = mapped_column(
        Text, ForeignKey("broker_accounts.id", ondelete="RESTRICT"), nullable=False
    )
    instrument_id: Mapped[str] = mapped_column(Text, ForeignKey("instruments.id", ondelete="RESTRICT"), nullable=False)
    open_transaction_id: Mapped[str] = mapped_column(
        Text, ForeignKey("transactions.id", ondelete="RESTRICT"), nullable=False
    )
    acquired_date: Mapped[str] = mapped_column(Text, nullable=False)
    acquired_at_utc: Mapped[str] = mapped_column(Text, nullable=False)
    original_quantity: Mapped[Decimal] = mapped_column(ExactDecimal(), nullable=False)
    adjusted_quantity: Mapped[Decimal] = mapped_column(ExactDecimal(), nullable=False)
    remaining_quantity: Mapped[Decimal] = mapped_column(ExactDecimal(), nullable=False)
    original_unit_price: Mapped[Decimal | None] = mapped_column(ExactDecimal(), nullable=True)
    total_cost_basis: Mapped[Decimal | None] = mapped_column(ExactDecimal(), nullable=True)
    remaining_cost_basis: Mapped[Decimal | None] = mapped_column(ExactDecimal(), nullable=True)
    cost_per_share: Mapped[Decimal | None] = mapped_column(ExactDecimal(), nullable=True)
    cost_basis_status: Mapped[str] = mapped_column(Text, nullable=False, default="UNKNOWN")
    currency: Mapped[str] = mapped_column(Text, nullable=False)
    is_closed: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    formula_version: Mapped[str] = mapped_column(Text, nullable=False)
    updated_at_utc: Mapped[str] = mapped_column(Text, nullable=False)


class FifoAllocationModel(Base):
    __tablename__ = "fifo_allocations"
    __table_args__ = (
        UniqueConstraint("sell_transaction_id", "tax_lot_id", "formula_version", name="uq_fifo_alloc_pair"),
        Index("ix_fifo_alloc_sell", "sell_transaction_id"),
        Index("ix_fifo_alloc_lot", "tax_lot_id"),
    )

    id: Mapped[str] = mapped_column(Text, primary_key=True)
    sell_transaction_id: Mapped[str] = mapped_column(
        Text, ForeignKey("transactions.id", ondelete="RESTRICT"), nullable=False
    )
    tax_lot_id: Mapped[str] = mapped_column(Text, ForeignKey("tax_lots.id", ondelete="RESTRICT"), nullable=False)
    allocated_quantity: Mapped[Decimal] = mapped_column(ExactDecimal(), nullable=False)
    allocated_cost_basis: Mapped[Decimal | None] = mapped_column(ExactDecimal(), nullable=True)
    proceeds_net: Mapped[Decimal | None] = mapped_column(ExactDecimal(), nullable=True)
    realized_pnl: Mapped[Decimal | None] = mapped_column(ExactDecimal(), nullable=True)
    pnl_status: Mapped[str] = mapped_column(Text, nullable=False, default="UNKNOWN")
    currency: Mapped[str] = mapped_column(Text, nullable=False)
    formula_version: Mapped[str] = mapped_column(Text, nullable=False)
    calculated_at_utc: Mapped[str] = mapped_column(Text, nullable=False)


class WeightedAvgCostLedgerModel(Base):
    __tablename__ = "weighted_avg_cost_ledger"
    __table_args__ = (
        CheckConstraint("environment IN ('mock', 'prod')", name="wac_env"),
        UniqueConstraint("transaction_id", "formula_version", name="uq_wac_tx_ver"),
        Index("ix_wac_account_inst_time", "account_id", "instrument_id", "effective_at_utc"),
    )

    id: Mapped[str] = mapped_column(Text, primary_key=True)
    environment: Mapped[str] = mapped_column(Text, nullable=False)
    account_id: Mapped[str] = mapped_column(
        Text, ForeignKey("broker_accounts.id", ondelete="RESTRICT"), nullable=False
    )
    instrument_id: Mapped[str] = mapped_column(Text, ForeignKey("instruments.id", ondelete="RESTRICT"), nullable=False)
    transaction_id: Mapped[str] = mapped_column(
        Text, ForeignKey("transactions.id", ondelete="RESTRICT"), nullable=False
    )
    effective_at_utc: Mapped[str] = mapped_column(Text, nullable=False)
    qty_after: Mapped[Decimal] = mapped_column(ExactDecimal(), nullable=False)
    total_cost_after: Mapped[Decimal | None] = mapped_column(ExactDecimal(), nullable=True)
    avg_unit_cost_after: Mapped[Decimal | None] = mapped_column(ExactDecimal(), nullable=True)
    disposed_cost_basis: Mapped[Decimal | None] = mapped_column(ExactDecimal(), nullable=True)
    realized_pnl: Mapped[Decimal | None] = mapped_column(ExactDecimal(), nullable=True)
    calc_status: Mapped[str] = mapped_column(Text, nullable=False, default="UNKNOWN")
    currency: Mapped[str] = mapped_column(Text, nullable=False)
    formula_version: Mapped[str] = mapped_column(Text, nullable=False)
    calculated_at_utc: Mapped[str] = mapped_column(Text, nullable=False)


class PositionModel(Base):
    __tablename__ = "positions"
    __table_args__ = (
        CheckConstraint("environment IN ('mock', 'prod')", name="positions_env"),
        UniqueConstraint("environment", "account_id", "instrument_id", name="uq_positions_acct_inst"),
        Index("ix_positions_env_qty", "environment", "account_id", "holding_quantity"),
    )

    id: Mapped[str] = mapped_column(Text, primary_key=True)
    environment: Mapped[str] = mapped_column(Text, nullable=False)
    account_id: Mapped[str] = mapped_column(
        Text, ForeignKey("broker_accounts.id", ondelete="RESTRICT"), nullable=False
    )
    instrument_id: Mapped[str] = mapped_column(Text, ForeignKey("instruments.id", ondelete="RESTRICT"), nullable=False)
    currency: Mapped[str] = mapped_column(Text, nullable=False)
    holding_quantity: Mapped[Decimal] = mapped_column(ExactDecimal(), nullable=False, default=Decimal("0"))
    available_quantity: Mapped[Decimal | None] = mapped_column(ExactDecimal(), nullable=True)
    wac_remaining_cost: Mapped[Decimal | None] = mapped_column(ExactDecimal(), nullable=True)
    wac_avg_cost: Mapped[Decimal | None] = mapped_column(ExactDecimal(), nullable=True)
    wac_unrealized_pnl: Mapped[Decimal | None] = mapped_column(ExactDecimal(), nullable=True)
    wac_unrealized_return_pct: Mapped[Decimal | None] = mapped_column(ExactDecimal(), nullable=True)
    wac_realized_pnl_cum: Mapped[Decimal | None] = mapped_column(ExactDecimal(), nullable=True)
    fifo_remaining_cost: Mapped[Decimal | None] = mapped_column(ExactDecimal(), nullable=True)
    fifo_avg_cost: Mapped[Decimal | None] = mapped_column(ExactDecimal(), nullable=True)
    fifo_unrealized_pnl: Mapped[Decimal | None] = mapped_column(ExactDecimal(), nullable=True)
    fifo_unrealized_return_pct: Mapped[Decimal | None] = mapped_column(ExactDecimal(), nullable=True)
    fifo_realized_pnl_cum: Mapped[Decimal | None] = mapped_column(ExactDecimal(), nullable=True)
    broker_reported_quantity: Mapped[Decimal | None] = mapped_column(ExactDecimal(), nullable=True)
    broker_reported_avg_cost: Mapped[Decimal | None] = mapped_column(ExactDecimal(), nullable=True)
    reconciliation_status: Mapped[str] = mapped_column(Text, nullable=False, default="UNKNOWN")
    latest_price: Mapped[Decimal | None] = mapped_column(ExactDecimal(), nullable=True)
    market_value: Mapped[Decimal | None] = mapped_column(ExactDecimal(), nullable=True)
    daily_pnl: Mapped[Decimal | None] = mapped_column(ExactDecimal(), nullable=True)
    calc_status: Mapped[str] = mapped_column(Text, nullable=False, default="UNKNOWN")
    formula_version: Mapped[str] = mapped_column(Text, nullable=False)
    quote_updated_at_utc: Mapped[str | None] = mapped_column(Text, nullable=True)
    updated_at_utc: Mapped[str] = mapped_column(Text, nullable=False)


class PositionSnapshotModel(Base):
    __tablename__ = "position_snapshots"
    __table_args__ = (
        CheckConstraint("environment IN ('mock', 'prod')", name="pos_snap_env"),
        UniqueConstraint("environment", "account_id", "instrument_id", "snapshot_date", name="uq_pos_snap_day"),
        Index("ix_pos_snap_date", "environment", "snapshot_date"),
    )

    id: Mapped[str] = mapped_column(Text, primary_key=True)
    environment: Mapped[str] = mapped_column(Text, nullable=False)
    account_id: Mapped[str] = mapped_column(
        Text, ForeignKey("broker_accounts.id", ondelete="RESTRICT"), nullable=False
    )
    instrument_id: Mapped[str] = mapped_column(Text, ForeignKey("instruments.id", ondelete="RESTRICT"), nullable=False)
    snapshot_date: Mapped[str] = mapped_column(Text, nullable=False)
    holding_quantity: Mapped[Decimal] = mapped_column(ExactDecimal(), nullable=False)
    close_price: Mapped[Decimal | None] = mapped_column(ExactDecimal(), nullable=True)
    market_value: Mapped[Decimal | None] = mapped_column(ExactDecimal(), nullable=True)
    wac_remaining_cost: Mapped[Decimal | None] = mapped_column(ExactDecimal(), nullable=True)
    fifo_remaining_cost: Mapped[Decimal | None] = mapped_column(ExactDecimal(), nullable=True)
    wac_unrealized_pnl: Mapped[Decimal | None] = mapped_column(ExactDecimal(), nullable=True)
    currency: Mapped[str] = mapped_column(Text, nullable=False)
    fx_rate_to_twd: Mapped[Decimal | None] = mapped_column(ExactDecimal(), nullable=True)
    formula_version: Mapped[str] = mapped_column(Text, nullable=False)
    created_at_utc: Mapped[str] = mapped_column(Text, nullable=False)


class BrokerReconciliationModel(Base):
    __tablename__ = "broker_reconciliations"
    __table_args__ = (
        CheckConstraint("environment IN ('mock', 'prod')", name="reconcile_env"),
        Index("ix_reconcile_account_time", "account_id", "checked_at_utc"),
        Index("ix_reconcile_status", "status"),
    )

    id: Mapped[str] = mapped_column(Text, primary_key=True)
    environment: Mapped[str] = mapped_column(Text, nullable=False)
    account_id: Mapped[str] = mapped_column(
        Text, ForeignKey("broker_accounts.id", ondelete="RESTRICT"), nullable=False
    )
    instrument_id: Mapped[str] = mapped_column(Text, ForeignKey("instruments.id", ondelete="RESTRICT"), nullable=False)
    ims_quantity: Mapped[Decimal] = mapped_column(ExactDecimal(), nullable=False)
    broker_quantity: Mapped[Decimal | None] = mapped_column(ExactDecimal(), nullable=True)
    quantity_diff: Mapped[Decimal | None] = mapped_column(ExactDecimal(), nullable=True)
    ims_wac_cost: Mapped[Decimal | None] = mapped_column(ExactDecimal(), nullable=True)
    broker_avg_cost: Mapped[Decimal | None] = mapped_column(ExactDecimal(), nullable=True)
    cost_diff: Mapped[Decimal | None] = mapped_column(ExactDecimal(), nullable=True)
    status: Mapped[str] = mapped_column(Text, nullable=False)
    source: Mapped[str] = mapped_column(Text, nullable=False)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    checked_at_utc: Mapped[str] = mapped_column(Text, nullable=False)


class LatestQuoteModel(Base):
    __tablename__ = "latest_quotes"
    __table_args__ = (
        CheckConstraint("environment IN ('mock', 'prod')", name="latest_quotes_env"),
        CheckConstraint("is_stale IN (0, 1)", name="latest_quotes_stale"),
        Index("ix_latest_quotes_stale", "is_stale", "received_at_utc"),
        Index("ix_latest_quotes_source", "source"),
    )

    instrument_id: Mapped[str] = mapped_column(
        Text, ForeignKey("instruments.id", ondelete="CASCADE"), primary_key=True
    )
    environment: Mapped[str] = mapped_column(Text, nullable=False)
    source: Mapped[str] = mapped_column(Text, nullable=False)
    exchange_scope: Mapped[str] = mapped_column(Text, nullable=False)
    last_price: Mapped[Decimal | None] = mapped_column(ExactDecimal(), nullable=True)
    open_price: Mapped[Decimal | None] = mapped_column(ExactDecimal(), nullable=True)
    high_price: Mapped[Decimal | None] = mapped_column(ExactDecimal(), nullable=True)
    low_price: Mapped[Decimal | None] = mapped_column(ExactDecimal(), nullable=True)
    prev_close_price: Mapped[Decimal | None] = mapped_column(ExactDecimal(), nullable=True)
    change_amount: Mapped[Decimal | None] = mapped_column(ExactDecimal(), nullable=True)
    change_pct: Mapped[Decimal | None] = mapped_column(ExactDecimal(), nullable=True)
    volume: Mapped[Decimal | None] = mapped_column(ExactDecimal(), nullable=True)
    currency: Mapped[str] = mapped_column(Text, nullable=False)
    freshness_status: Mapped[str] = mapped_column(Text, nullable=False, default="UNKNOWN")
    delay_seconds: Mapped[int | None] = mapped_column(Integer, nullable=True)
    market_session: Mapped[str] = mapped_column(Text, nullable=False, default="UNKNOWN")
    is_stale: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    trade_date: Mapped[str | None] = mapped_column(Text, nullable=True)
    quote_time_utc: Mapped[str | None] = mapped_column(Text, nullable=True)
    received_at_utc: Mapped[str] = mapped_column(Text, nullable=False)


class HistoricalQuoteModel(Base):
    __tablename__ = "historical_quotes"
    __table_args__ = (
        UniqueConstraint("instrument_id", "timeframe", "trade_date", "source", name="uq_hist_quotes_bar"),
        Index("ix_hist_quotes_lookup", "instrument_id", "timeframe", "trade_date"),
    )

    id: Mapped[str] = mapped_column(Text, primary_key=True)
    instrument_id: Mapped[str] = mapped_column(Text, ForeignKey("instruments.id", ondelete="CASCADE"), nullable=False)
    timeframe: Mapped[str] = mapped_column(Text, nullable=False, default="1D")
    trade_date: Mapped[str] = mapped_column(Text, nullable=False)
    open_price: Mapped[Decimal | None] = mapped_column(ExactDecimal(), nullable=True)
    high_price: Mapped[Decimal | None] = mapped_column(ExactDecimal(), nullable=True)
    low_price: Mapped[Decimal | None] = mapped_column(ExactDecimal(), nullable=True)
    close_price: Mapped[Decimal] = mapped_column(ExactDecimal(), nullable=False)
    adjusted_close: Mapped[Decimal | None] = mapped_column(ExactDecimal(), nullable=True)
    volume: Mapped[Decimal | None] = mapped_column(ExactDecimal(), nullable=True)
    currency: Mapped[str] = mapped_column(Text, nullable=False)
    source: Mapped[str] = mapped_column(Text, nullable=False)
    received_at_utc: Mapped[str] = mapped_column(Text, nullable=False)


class ExchangeRateModel(Base):
    __tablename__ = "exchange_rates"
    __table_args__ = (
        UniqueConstraint("base_currency", "quote_currency", "rate_date", "source", name="uq_fx_pair_date_src"),
        Index("ix_fx_latest", "base_currency", "quote_currency", "rate_date"),
    )

    id: Mapped[str] = mapped_column(Text, primary_key=True)
    base_currency: Mapped[str] = mapped_column(Text, nullable=False)
    quote_currency: Mapped[str] = mapped_column(Text, nullable=False)
    rate: Mapped[Decimal] = mapped_column(ExactDecimal(), nullable=False)
    rate_type: Mapped[str] = mapped_column(Text, nullable=False, default="REFERENCE")
    source: Mapped[str] = mapped_column(Text, nullable=False)
    rate_date: Mapped[str] = mapped_column(Text, nullable=False)
    observed_at_utc: Mapped[str] = mapped_column(Text, nullable=False)
    received_at_utc: Mapped[str] = mapped_column(Text, nullable=False)


class DividendModel(Base):
    __tablename__ = "dividends"
    __table_args__ = (
        CheckConstraint("environment IN ('mock', 'prod')", name="dividends_env"),
        CheckConstraint("is_reinvested IN (0, 1)", name="dividends_reinvested"),
        CheckConstraint("status IN ('ESTIMATED', 'CONFIRMED', 'PAID')", name="dividends_status"),
        UniqueConstraint(
            "environment", "account_id", "instrument_id", "ex_dividend_date", "dividend_type", name="uq_dividends_acct_ex"
        ),
        Index("ix_dividends_dates", "ex_dividend_date", "payment_date"),
        Index("ix_dividends_status", "account_id", "status"),
    )

    id: Mapped[str] = mapped_column(Text, primary_key=True)
    environment: Mapped[str] = mapped_column(Text, nullable=False)
    account_id: Mapped[str] = mapped_column(
        Text, ForeignKey("broker_accounts.id", ondelete="RESTRICT"), nullable=False
    )
    instrument_id: Mapped[str] = mapped_column(Text, ForeignKey("instruments.id", ondelete="RESTRICT"), nullable=False)
    dividend_type: Mapped[str] = mapped_column(Text, nullable=False, default="CASH")
    ex_dividend_date: Mapped[str] = mapped_column(Text, nullable=False)
    payment_date: Mapped[str | None] = mapped_column(Text, nullable=True)
    eligible_quantity: Mapped[Decimal | None] = mapped_column(ExactDecimal(), nullable=True)
    cash_per_share: Mapped[Decimal | None] = mapped_column(ExactDecimal(), nullable=True)
    estimated_gross_amount: Mapped[Decimal | None] = mapped_column(ExactDecimal(), nullable=True)
    actual_gross_amount: Mapped[Decimal | None] = mapped_column(ExactDecimal(), nullable=True)
    withholding_tax: Mapped[Decimal | None] = mapped_column(ExactDecimal(), nullable=True)
    actual_net_amount: Mapped[Decimal | None] = mapped_column(ExactDecimal(), nullable=True)
    currency: Mapped[str] = mapped_column(Text, nullable=False)
    fx_rate_to_base: Mapped[Decimal | None] = mapped_column(ExactDecimal(), nullable=True)
    is_reinvested: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    status: Mapped[str] = mapped_column(Text, nullable=False, default="ESTIMATED")
    source: Mapped[str] = mapped_column(Text, nullable=False)
    created_at_utc: Mapped[str] = mapped_column(Text, nullable=False)
    updated_at_utc: Mapped[str] = mapped_column(Text, nullable=False)


class CorporateActionModel(Base):
    __tablename__ = "corporate_actions"
    __table_args__ = (
        CheckConstraint("environment IN ('mock', 'prod')", name="corp_actions_env"),
        UniqueConstraint("environment", "instrument_id", "action_type", "effective_date", name="uq_corp_action"),
        Index("ix_corp_action_inst_date", "instrument_id", "effective_date"),
    )

    id: Mapped[str] = mapped_column(Text, primary_key=True)
    environment: Mapped[str] = mapped_column(Text, nullable=False)
    instrument_id: Mapped[str] = mapped_column(Text, ForeignKey("instruments.id", ondelete="RESTRICT"), nullable=False)
    action_type: Mapped[str] = mapped_column(Text, nullable=False)
    effective_date: Mapped[str] = mapped_column(Text, nullable=False)
    ratio_numerator: Mapped[Decimal] = mapped_column(ExactDecimal(), nullable=False)
    ratio_denominator: Mapped[Decimal] = mapped_column(ExactDecimal(), nullable=False)
    status: Mapped[str] = mapped_column(Text, nullable=False, default="PENDING")
    source: Mapped[str] = mapped_column(Text, nullable=False)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at_utc: Mapped[str] = mapped_column(Text, nullable=False)


class PortfolioPerformanceMetricModel(Base):
    __tablename__ = "portfolio_performance_metrics"
    __table_args__ = (
        CheckConstraint("environment IN ('mock', 'prod')", name="perf_env"),
        CheckConstraint("cost_method IN ('WEIGHTED_AVG', 'FIFO')", name="perf_cost_method"),
        UniqueConstraint(
            "environment",
            "scope_type",
            "scope_key",
            "period_type",
            "as_of_date",
            "cost_method",
            "formula_version",
            name="uq_perf_metric",
        ),
        Index("ix_perf_lookup", "environment", "scope_type", "period_type", "as_of_date"),
    )

    id: Mapped[str] = mapped_column(Text, primary_key=True)
    environment: Mapped[str] = mapped_column(Text, nullable=False)
    scope_type: Mapped[str] = mapped_column(Text, nullable=False)
    scope_key: Mapped[str] = mapped_column(Text, nullable=False)
    account_id: Mapped[str | None] = mapped_column(
        Text, ForeignKey("broker_accounts.id", ondelete="CASCADE"), nullable=True
    )
    instrument_id: Mapped[str | None] = mapped_column(
        Text, ForeignKey("instruments.id", ondelete="CASCADE"), nullable=True
    )
    period_type: Mapped[str] = mapped_column(Text, nullable=False)
    period_start_date: Mapped[str] = mapped_column(Text, nullable=False)
    as_of_date: Mapped[str] = mapped_column(Text, nullable=False)
    cost_method: Mapped[str] = mapped_column(Text, nullable=False)
    base_currency: Mapped[str] = mapped_column(Text, nullable=False)
    total_return_pct: Mapped[Decimal | None] = mapped_column(ExactDecimal(), nullable=True)
    total_return_with_div_pct: Mapped[Decimal | None] = mapped_column(ExactDecimal(), nullable=True)
    fx_pnl_amount: Mapped[Decimal | None] = mapped_column(ExactDecimal(), nullable=True)
    xirr_pct: Mapped[Decimal | None] = mapped_column(ExactDecimal(), nullable=True)
    twr_pct: Mapped[Decimal | None] = mapped_column(ExactDecimal(), nullable=True)
    max_drawdown_pct: Mapped[Decimal | None] = mapped_column(ExactDecimal(), nullable=True)
    concentration_hhi: Mapped[Decimal | None] = mapped_column(ExactDecimal(), nullable=True)
    calc_status: Mapped[str] = mapped_column(Text, nullable=False, default="UNKNOWN")
    formula_version: Mapped[str] = mapped_column(Text, nullable=False)
    calculated_at_utc: Mapped[str] = mapped_column(Text, nullable=False)
