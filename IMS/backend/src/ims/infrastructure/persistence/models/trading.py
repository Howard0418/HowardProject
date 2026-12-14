"""Imports, Read-Only Orders, Executions, Corrections & Unified Ledger ORM Models (6 tables)."""

from __future__ import annotations

from decimal import Decimal

from sqlalchemy import CheckConstraint, ForeignKey, Index, Integer, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from ims.infrastructure.persistence.database import Base
from ims.infrastructure.persistence.types import ExactDecimal


class ImportBatchModel(Base):
    __tablename__ = "import_batches"
    __table_args__ = (
        CheckConstraint("environment IN ('mock', 'prod')", name="import_batches_env"),
        UniqueConstraint("environment", "account_id", "source_type", "content_sha256", name="uq_import_batches_hash"),
        Index("ix_import_batches_account_time", "account_id", "created_at_utc"),
    )

    id: Mapped[str] = mapped_column(Text, primary_key=True)
    environment: Mapped[str] = mapped_column(Text, nullable=False)
    account_id: Mapped[str] = mapped_column(
        Text, ForeignKey("broker_accounts.id", ondelete="RESTRICT"), nullable=False
    )
    source_type: Mapped[str] = mapped_column(Text, nullable=False)
    source_name: Mapped[str] = mapped_column(Text, nullable=False)
    content_sha256: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(Text, nullable=False)
    total_rows: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    inserted_rows: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    duplicate_rows: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    error_rows: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    error_summary_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    imported_by: Mapped[str | None] = mapped_column(Text, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    created_at_utc: Mapped[str] = mapped_column(Text, nullable=False)


class OrderModel(Base):
    __tablename__ = "orders"
    __table_args__ = (
        CheckConstraint("environment IN ('mock', 'prod')", name="orders_env"),
        CheckConstraint("side IN ('BUY', 'SELL')", name="orders_side"),
        CheckConstraint(
            "status IN ('OPEN', 'PARTIALLY_FILLED', 'FILLED', 'CANCELLED', 'REJECTED', 'UNCONFIRMED')",
            name="orders_status",
        ),
        UniqueConstraint("environment", "account_id", "source", "external_order_id", name="uq_orders_ext_id"),
        Index("ix_orders_account_status", "account_id", "status", "ordered_at_utc"),
        Index("ix_orders_symbol_date", "instrument_id", "trade_date"),
    )

    id: Mapped[str] = mapped_column(Text, primary_key=True)
    environment: Mapped[str] = mapped_column(Text, nullable=False)
    account_id: Mapped[str] = mapped_column(
        Text, ForeignKey("broker_accounts.id", ondelete="RESTRICT"), nullable=False
    )
    instrument_id: Mapped[str] = mapped_column(Text, ForeignKey("instruments.id", ondelete="RESTRICT"), nullable=False)
    source: Mapped[str] = mapped_column(Text, nullable=False)
    external_order_id: Mapped[str] = mapped_column(Text, nullable=False)
    side: Mapped[str] = mapped_column(Text, nullable=False)
    order_price: Mapped[Decimal | None] = mapped_column(ExactDecimal(), nullable=True)
    order_quantity: Mapped[Decimal] = mapped_column(ExactDecimal(), nullable=False)
    filled_quantity: Mapped[Decimal] = mapped_column(ExactDecimal(), nullable=False, default=Decimal("0"))
    avg_filled_price: Mapped[Decimal | None] = mapped_column(ExactDecimal(), nullable=True)
    currency: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(Text, nullable=False, default="UNCONFIRMED")
    trade_date: Mapped[str] = mapped_column(Text, nullable=False)
    ordered_at_utc: Mapped[str] = mapped_column(Text, nullable=False)
    received_at_utc: Mapped[str] = mapped_column(Text, nullable=False)
    updated_at_utc: Mapped[str] = mapped_column(Text, nullable=False)


class OrderStatusHistoryModel(Base):
    __tablename__ = "order_status_history"
    __table_args__ = (
        UniqueConstraint("order_id", "sequence_no", name="uq_order_hist_seq"),
        Index("ix_order_hist_order_time", "order_id", "occurred_at_utc"),
    )

    id: Mapped[str] = mapped_column(Text, primary_key=True)
    order_id: Mapped[str] = mapped_column(Text, ForeignKey("orders.id", ondelete="CASCADE"), nullable=False)
    sequence_no: Mapped[int] = mapped_column(Integer, nullable=False)
    previous_status: Mapped[str | None] = mapped_column(Text, nullable=True)
    new_status: Mapped[str] = mapped_column(Text, nullable=False)
    filled_quantity_snapshot: Mapped[Decimal] = mapped_column(ExactDecimal(), nullable=False, default=Decimal("0"))
    reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    source: Mapped[str] = mapped_column(Text, nullable=False)
    occurred_at_utc: Mapped[str] = mapped_column(Text, nullable=False)
    received_at_utc: Mapped[str] = mapped_column(Text, nullable=False)


class ExecutionModel(Base):
    __tablename__ = "executions"
    __table_args__ = (
        CheckConstraint("environment IN ('mock', 'prod')", name="executions_env"),
        CheckConstraint("side IN ('BUY', 'SELL')", name="executions_side"),
        CheckConstraint("fee_status IN ('ACTUAL', 'ESTIMATED', 'UNKNOWN')", name="executions_fee_status"),
        CheckConstraint("tax_status IN ('ACTUAL', 'ESTIMATED', 'UNKNOWN')", name="executions_tax_status"),
        CheckConstraint("is_superseded IN (0, 1)", name="executions_superseded"),
        UniqueConstraint("environment", "account_id", "source", "external_execution_id", name="uq_executions_dedup"),
        Index("ix_executions_account_time", "account_id", "executed_at_utc"),
        Index("ix_executions_order", "order_id"),
        Index("ix_executions_instrument_date", "instrument_id", "trade_date"),
    )

    id: Mapped[str] = mapped_column(Text, primary_key=True)
    environment: Mapped[str] = mapped_column(Text, nullable=False)
    account_id: Mapped[str] = mapped_column(
        Text, ForeignKey("broker_accounts.id", ondelete="RESTRICT"), nullable=False
    )
    order_id: Mapped[str | None] = mapped_column(Text, ForeignKey("orders.id", ondelete="SET NULL"), nullable=True)
    instrument_id: Mapped[str] = mapped_column(Text, ForeignKey("instruments.id", ondelete="RESTRICT"), nullable=False)
    import_batch_id: Mapped[str | None] = mapped_column(
        Text, ForeignKey("import_batches.id", ondelete="SET NULL"), nullable=True
    )
    source: Mapped[str] = mapped_column(Text, nullable=False)
    external_execution_id: Mapped[str] = mapped_column(Text, nullable=False)
    side: Mapped[str] = mapped_column(Text, nullable=False)
    price: Mapped[Decimal] = mapped_column(ExactDecimal(), nullable=False)
    quantity: Mapped[Decimal] = mapped_column(ExactDecimal(), nullable=False)
    gross_amount: Mapped[Decimal] = mapped_column(ExactDecimal(), nullable=False)
    fee_amount: Mapped[Decimal | None] = mapped_column(ExactDecimal(), nullable=True)
    fee_status: Mapped[str] = mapped_column(Text, nullable=False, default="UNKNOWN")
    tax_amount: Mapped[Decimal | None] = mapped_column(ExactDecimal(), nullable=True)
    tax_status: Mapped[str] = mapped_column(Text, nullable=False, default="UNKNOWN")
    currency: Mapped[str] = mapped_column(Text, nullable=False)
    trade_date: Mapped[str] = mapped_column(Text, nullable=False)
    settlement_date: Mapped[str | None] = mapped_column(Text, nullable=True)
    executed_at_utc: Mapped[str] = mapped_column(Text, nullable=False)
    received_at_utc: Mapped[str] = mapped_column(Text, nullable=False)
    is_superseded: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    created_at_utc: Mapped[str] = mapped_column(Text, nullable=False)


class ExecutionCorrectionModel(Base):
    __tablename__ = "execution_corrections"
    __table_args__ = (
        UniqueConstraint("original_execution_id", "external_correction_id", name="uq_exec_corr_ext"),
        Index("ix_exec_corr_orig", "original_execution_id", "occurred_at_utc"),
    )

    id: Mapped[str] = mapped_column(Text, primary_key=True)
    original_execution_id: Mapped[str] = mapped_column(
        Text, ForeignKey("executions.id", ondelete="RESTRICT"), nullable=False
    )
    replacement_execution_id: Mapped[str | None] = mapped_column(
        Text, ForeignKey("executions.id", ondelete="SET NULL"), nullable=True
    )
    external_correction_id: Mapped[str | None] = mapped_column(Text, nullable=True)
    correction_type: Mapped[str] = mapped_column(Text, nullable=False)
    before_snapshot_json: Mapped[str] = mapped_column(Text, nullable=False)
    after_snapshot_json: Mapped[str] = mapped_column(Text, nullable=False)
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    occurred_at_utc: Mapped[str] = mapped_column(Text, nullable=False)
    received_at_utc: Mapped[str] = mapped_column(Text, nullable=False)


class TransactionModel(Base):
    __tablename__ = "transactions"
    __table_args__ = (
        CheckConstraint("environment IN ('mock', 'prod')", name="transactions_env"),
        CheckConstraint("fee_status IN ('ACTUAL', 'ESTIMATED', 'UNKNOWN')", name="tx_fee_status"),
        CheckConstraint("tax_status IN ('ACTUAL', 'ESTIMATED', 'UNKNOWN')", name="tx_tax_status"),
        CheckConstraint(
            "fx_rate_status IN ('ACTUAL', 'REFERENCE', 'UNKNOWN', 'NOT_APPLICABLE')",
            name="tx_fx_status",
        ),
        CheckConstraint("is_voided IN (0, 1)", name="tx_is_voided"),
        UniqueConstraint("execution_id", name="uq_transactions_exec"),
        Index("ix_transactions_replay", "environment", "account_id", "instrument_id", "effective_at_utc", "sequence_no"),
    )

    id: Mapped[str] = mapped_column(Text, primary_key=True)
    environment: Mapped[str] = mapped_column(Text, nullable=False)
    account_id: Mapped[str] = mapped_column(
        Text, ForeignKey("broker_accounts.id", ondelete="RESTRICT"), nullable=False
    )
    instrument_id: Mapped[str] = mapped_column(Text, ForeignKey("instruments.id", ondelete="RESTRICT"), nullable=False)
    tx_type: Mapped[str] = mapped_column(Text, nullable=False)
    execution_id: Mapped[str | None] = mapped_column(
        Text, ForeignKey("executions.id", ondelete="RESTRICT"), nullable=True
    )
    dividend_id: Mapped[str | None] = mapped_column(
        Text, ForeignKey("dividends.id", ondelete="RESTRICT"), nullable=True
    )
    corporate_action_id: Mapped[str | None] = mapped_column(
        Text, ForeignKey("corporate_actions.id", ondelete="RESTRICT"), nullable=True
    )
    quantity_delta: Mapped[Decimal] = mapped_column(ExactDecimal(), nullable=False)
    unit_price: Mapped[Decimal | None] = mapped_column(ExactDecimal(), nullable=True)
    fee_amount: Mapped[Decimal | None] = mapped_column(ExactDecimal(), nullable=True)
    fee_status: Mapped[str] = mapped_column(Text, nullable=False, default="UNKNOWN")
    tax_amount: Mapped[Decimal | None] = mapped_column(ExactDecimal(), nullable=True)
    tax_status: Mapped[str] = mapped_column(Text, nullable=False, default="UNKNOWN")
    net_cash_amount: Mapped[Decimal | None] = mapped_column(ExactDecimal(), nullable=True)
    currency: Mapped[str] = mapped_column(Text, nullable=False)
    fx_rate_to_base: Mapped[Decimal | None] = mapped_column(ExactDecimal(), nullable=True)
    fx_rate_status: Mapped[str] = mapped_column(Text, nullable=False, default="UNKNOWN")
    trade_date: Mapped[str] = mapped_column(Text, nullable=False)
    effective_at_utc: Mapped[str] = mapped_column(Text, nullable=False)
    sequence_no: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    is_voided: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at_utc: Mapped[str] = mapped_column(Text, nullable=False)
