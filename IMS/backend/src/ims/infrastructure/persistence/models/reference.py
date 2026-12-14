"""Brokers, Accounts, Markets, Calendar, Instruments & Sync Checkpoints ORM Models (6 tables)."""

from __future__ import annotations

from decimal import Decimal

from sqlalchemy import CheckConstraint, ForeignKey, Index, Integer, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from ims.infrastructure.persistence.database import Base
from ims.infrastructure.persistence.types import ExactDecimal


class BrokerModel(Base):
    __tablename__ = "brokers"
    __table_args__ = (
        UniqueConstraint("broker_code", name="uq_brokers_code"),
        CheckConstraint("read_only_verified IN ('CONFIRMED', 'UNKNOWN', 'BLOCKED')", name="brokers_readonly"),
        CheckConstraint("is_enabled IN (0, 1)", name="brokers_enabled"),
        Index("ix_brokers_adapter_type", "adapter_type"),
    )

    id: Mapped[str] = mapped_column(Text, primary_key=True)
    broker_code: Mapped[str] = mapped_column(Text, nullable=False)
    display_name: Mapped[str] = mapped_column(Text, nullable=False)
    adapter_type: Mapped[str] = mapped_column(Text, nullable=False)
    read_only_verified: Mapped[str] = mapped_column(Text, nullable=False, default="UNKNOWN")
    capabilities_json: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    is_enabled: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    created_at_utc: Mapped[str] = mapped_column(Text, nullable=False)
    updated_at_utc: Mapped[str] = mapped_column(Text, nullable=False)


class BrokerAccountModel(Base):
    __tablename__ = "broker_accounts"
    __table_args__ = (
        CheckConstraint("environment IN ('mock', 'prod')", name="broker_accounts_env"),
        CheckConstraint(
            "account_type IN ('TW_STOCK', 'US_SUB_BROKERAGE', 'OVERSEAS', 'MOCK')",
            name="broker_accounts_type",
        ),
        CheckConstraint("is_active IN (0, 1)", name="broker_accounts_active"),
        UniqueConstraint("environment", "broker_id", "account_alias", name="uq_broker_accounts_env_code"),
        Index("ix_broker_accounts_env_active", "environment", "is_active"),
        Index("ix_broker_accounts_type", "account_type"),
    )

    id: Mapped[str] = mapped_column(Text, primary_key=True)
    broker_id: Mapped[str] = mapped_column(Text, ForeignKey("brokers.id", ondelete="RESTRICT"), nullable=False)
    environment: Mapped[str] = mapped_column(Text, nullable=False)
    account_alias: Mapped[str] = mapped_column(Text, nullable=False)
    masked_account_no: Mapped[str | None] = mapped_column(Text, nullable=True)
    account_type: Mapped[str] = mapped_column(Text, nullable=False)
    base_currency: Mapped[str] = mapped_column(Text, nullable=False)
    data_source_type: Mapped[str] = mapped_column(Text, nullable=False)
    secret_ref_key: Mapped[str | None] = mapped_column(Text, nullable=True)
    connection_status: Mapped[str] = mapped_column(Text, nullable=False, default="DISCONNECTED")
    last_synced_at_utc: Mapped[str | None] = mapped_column(Text, nullable=True)
    is_active: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    created_at_utc: Mapped[str] = mapped_column(Text, nullable=False)
    updated_at_utc: Mapped[str] = mapped_column(Text, nullable=False)


class MarketModel(Base):
    __tablename__ = "markets"
    __table_args__ = (
        CheckConstraint("supports_extended_hours IN (0, 1)", name="markets_ext_hours"),
        Index("ix_markets_country", "country_code"),
    )

    market_code: Mapped[str] = mapped_column(Text, primary_key=True)
    display_name: Mapped[str] = mapped_column(Text, nullable=False)
    country_code: Mapped[str] = mapped_column(Text, nullable=False)
    timezone: Mapped[str] = mapped_column(Text, nullable=False)
    default_currency: Mapped[str] = mapped_column(Text, nullable=False)
    color_convention: Mapped[str] = mapped_column(Text, nullable=False)
    regular_open_local: Mapped[str] = mapped_column(Text, nullable=False)
    regular_close_local: Mapped[str] = mapped_column(Text, nullable=False)
    supports_extended_hours: Mapped[int] = mapped_column(Integer, nullable=False, default=0)


class MarketCalendarDayModel(Base):
    __tablename__ = "market_calendar_days"
    __table_args__ = (
        CheckConstraint("is_trading_day IN (0, 1)", name="cal_trading_day"),
        CheckConstraint("is_dst_active IN (0, 1)", name="cal_dst_active"),
        UniqueConstraint("market_code", "trade_date", name="uq_market_calendar_day"),
        Index("ix_market_calendar_date", "market_code", "trade_date", "is_trading_day"),
    )

    id: Mapped[str] = mapped_column(Text, primary_key=True)
    market_code: Mapped[str] = mapped_column(
        Text, ForeignKey("markets.market_code", ondelete="CASCADE"), nullable=False
    )
    trade_date: Mapped[str] = mapped_column(Text, nullable=False)
    is_trading_day: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    is_dst_active: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    pre_market_open_utc: Mapped[str | None] = mapped_column(Text, nullable=True)
    regular_open_utc: Mapped[str | None] = mapped_column(Text, nullable=True)
    regular_close_utc: Mapped[str | None] = mapped_column(Text, nullable=True)
    post_market_close_utc: Mapped[str | None] = mapped_column(Text, nullable=True)
    holiday_name: Mapped[str | None] = mapped_column(Text, nullable=True)


class InstrumentModel(Base):
    __tablename__ = "instruments"
    __table_args__ = (
        CheckConstraint("asset_type IN ('STOCK', 'ETF')", name="instruments_asset_type"),
        CheckConstraint("supports_fractional IN (0, 1)", name="instruments_fractional"),
        CheckConstraint("is_watched IN (0, 1)", name="instruments_watched"),
        UniqueConstraint("market_code", "symbol", name="uq_instruments_market_symbol"),
        Index("ix_instruments_symbol", "symbol"),
        Index("ix_instruments_asset_type", "asset_type"),
    )

    id: Mapped[str] = mapped_column(Text, primary_key=True)
    market_code: Mapped[str] = mapped_column(
        Text, ForeignKey("markets.market_code", ondelete="RESTRICT"), nullable=False
    )
    symbol: Mapped[str] = mapped_column(Text, nullable=False)
    name_zh: Mapped[str | None] = mapped_column(Text, nullable=True)
    name_en: Mapped[str | None] = mapped_column(Text, nullable=True)
    asset_type: Mapped[str] = mapped_column(Text, nullable=False)
    currency: Mapped[str] = mapped_column(Text, nullable=False)
    sector: Mapped[str | None] = mapped_column(Text, nullable=True)
    lot_size: Mapped[Decimal] = mapped_column(ExactDecimal(), nullable=False, default=Decimal("1"))
    supports_fractional: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    is_watched: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    created_at_utc: Mapped[str] = mapped_column(Text, nullable=False)
    updated_at_utc: Mapped[str] = mapped_column(Text, nullable=False)


class ApiSyncCheckpointModel(Base):
    __tablename__ = "api_sync_checkpoints"
    __table_args__ = (
        CheckConstraint("environment IN ('mock', 'prod')", name="sync_ckpt_env"),
        UniqueConstraint("environment", "account_id", "source", "sync_scope", name="uq_sync_ckpt"),
        Index("ix_sync_ckpt_status", "last_status", "last_synced_at_utc"),
    )

    id: Mapped[str] = mapped_column(Text, primary_key=True)
    environment: Mapped[str] = mapped_column(Text, nullable=False)
    account_id: Mapped[str | None] = mapped_column(
        Text, ForeignKey("broker_accounts.id", ondelete="CASCADE"), nullable=True
    )
    source: Mapped[str] = mapped_column(Text, nullable=False)
    sync_scope: Mapped[str] = mapped_column(Text, nullable=False)
    last_cursor: Mapped[str | None] = mapped_column(Text, nullable=True)
    last_event_at_utc: Mapped[str | None] = mapped_column(Text, nullable=True)
    last_synced_at_utc: Mapped[str | None] = mapped_column(Text, nullable=True)
    last_status: Mapped[str] = mapped_column(Text, nullable=False, default="NEVER")
    last_error_summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    updated_at_utc: Mapped[str] = mapped_column(Text, nullable=False)
