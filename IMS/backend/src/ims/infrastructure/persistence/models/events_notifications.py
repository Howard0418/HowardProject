"""Notifications, Free Quotas & SQLite Transactional Outbox ORM Models (6 tables)."""

from __future__ import annotations

from sqlalchemy import CheckConstraint, ForeignKey, Index, Integer, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from ims.infrastructure.persistence.database import Base


class NotificationChannelModel(Base):
    __tablename__ = "notification_channels"
    __table_args__ = (
        CheckConstraint("is_enabled IN (0, 1)", name="notify_chan_enabled"),
        CheckConstraint("is_free_tier_only IN (0, 1)", name="notify_chan_free"),
        CheckConstraint("supports_delivery_receipt IN (0, 1)", name="notify_chan_receipt"),
        UniqueConstraint("channel_code", name="uq_notify_channels_code"),
        Index("ix_notify_channels_enabled", "is_enabled", "fallback_priority"),
    )

    id: Mapped[str] = mapped_column(Text, primary_key=True)
    channel_code: Mapped[str] = mapped_column(Text, nullable=False)
    display_name: Mapped[str] = mapped_column(Text, nullable=False)
    is_enabled: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    is_free_tier_only: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    supports_delivery_receipt: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    fallback_priority: Mapped[int] = mapped_column(Integer, nullable=False, default=100)
    secret_ref_key: Mapped[str | None] = mapped_column(Text, nullable=True)
    config_json: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    updated_at_utc: Mapped[str] = mapped_column(Text, nullable=False)


class NotificationQuotaModel(Base):
    __tablename__ = "notification_quotas"
    __table_args__ = (
        CheckConstraint("used_count >= 0", name="notify_quota_used"),
        CheckConstraint("exhausted_action IN ('STOP', 'FALLBACK')", name="notify_quota_action"),
        UniqueConstraint("channel_id", "period_type", "period_start_utc", name="uq_notify_quota_period"),
        Index("ix_notify_quota_active", "channel_id", "period_end_utc"),
    )

    id: Mapped[str] = mapped_column(Text, primary_key=True)
    channel_id: Mapped[str] = mapped_column(
        Text, ForeignKey("notification_channels.id", ondelete="CASCADE"), nullable=False
    )
    period_type: Mapped[str] = mapped_column(Text, nullable=False, default="MONTHLY")
    period_start_utc: Mapped[str] = mapped_column(Text, nullable=False)
    period_end_utc: Mapped[str] = mapped_column(Text, nullable=False)
    configured_limit: Mapped[int | None] = mapped_column(Integer, nullable=True)
    used_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    exhausted_action: Mapped[str] = mapped_column(Text, nullable=False, default="FALLBACK")
    warn_threshold_pct: Mapped[int] = mapped_column(Integer, nullable=False, default=80)
    updated_at_utc: Mapped[str] = mapped_column(Text, nullable=False)


class NotificationRuleModel(Base):
    __tablename__ = "notification_rules"
    __table_args__ = (
        CheckConstraint("environment IN ('mock', 'prod')", name="notify_rules_env"),
        CheckConstraint("cooldown_seconds >= 0", name="notify_rules_cooldown"),
        CheckConstraint("bypass_quiet_hours IN (0, 1)", name="notify_rules_bypass"),
        CheckConstraint("allow_free_fallback IN (0, 1)", name="notify_rules_fallback"),
        CheckConstraint("is_enabled IN (0, 1)", name="notify_rules_enabled"),
        Index("ix_notify_rules_eval", "environment", "is_enabled", "event_type", "instrument_id"),
    )

    id: Mapped[str] = mapped_column(Text, primary_key=True)
    environment: Mapped[str] = mapped_column(Text, nullable=False)
    user_id: Mapped[str] = mapped_column(Text, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    rule_name: Mapped[str] = mapped_column(Text, nullable=False)
    event_type: Mapped[str] = mapped_column(Text, nullable=False)
    account_id: Mapped[str | None] = mapped_column(
        Text, ForeignKey("broker_accounts.id", ondelete="CASCADE"), nullable=True
    )
    instrument_id: Mapped[str | None] = mapped_column(
        Text, ForeignKey("instruments.id", ondelete="CASCADE"), nullable=True
    )
    condition_json: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    trigger_mode: Mapped[str] = mapped_column(Text, nullable=False, default="EDGE_CROSS")
    last_eval_state: Mapped[str | None] = mapped_column(Text, nullable=True)
    rearm_condition_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    cooldown_seconds: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    last_triggered_at_utc: Mapped[str | None] = mapped_column(Text, nullable=True)
    priority: Mapped[str] = mapped_column(Text, nullable=False, default="NORMAL")
    quiet_hours_start_local: Mapped[str | None] = mapped_column(Text, nullable=True)
    quiet_hours_end_local: Mapped[str | None] = mapped_column(Text, nullable=True)
    bypass_quiet_hours: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    target_channels_json: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    allow_free_fallback: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    privacy_mask_override: Mapped[int | None] = mapped_column(Integer, nullable=True)
    is_enabled: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    created_at_utc: Mapped[str] = mapped_column(Text, nullable=False)
    updated_at_utc: Mapped[str] = mapped_column(Text, nullable=False)


class NotificationQueueDeliveryModel(Base):
    __tablename__ = "notification_queue_deliveries"
    __table_args__ = (
        CheckConstraint("environment IN ('mock', 'prod')", name="notify_deliv_env"),
        CheckConstraint("is_privacy_masked IN (0, 1)", name="notify_deliv_masked"),
        CheckConstraint(
            "status IN ('SCHEDULED', 'SENT', 'DELIVERED_CONFIRMED', 'FAILED', 'SUPPRESSED')",
            name="notify_deliv_status",
        ),
        UniqueConstraint("environment", "dedup_key", "channel_id", name="uq_notify_dedup"),
        Index("ix_notify_queue_poll", "status", "next_retry_at_utc", "priority"),
        Index("ix_notify_history", "environment", "created_at_utc"),
    )

    id: Mapped[str] = mapped_column(Text, primary_key=True)
    environment: Mapped[str] = mapped_column(Text, nullable=False)
    dedup_key: Mapped[str] = mapped_column(Text, nullable=False)
    rule_id: Mapped[str | None] = mapped_column(
        Text, ForeignKey("notification_rules.id", ondelete="SET NULL"), nullable=True
    )
    source_event_id: Mapped[str | None] = mapped_column(Text, nullable=True)
    channel_id: Mapped[str] = mapped_column(
        Text, ForeignKey("notification_channels.id", ondelete="RESTRICT"), nullable=False
    )
    fallback_from_delivery_id: Mapped[str | None] = mapped_column(
        Text, ForeignKey("notification_queue_deliveries.id", ondelete="SET NULL"), nullable=True
    )
    priority: Mapped[str] = mapped_column(Text, nullable=False, default="NORMAL")
    is_privacy_masked: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    title: Mapped[str] = mapped_column(Text, nullable=False)
    body: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(Text, nullable=False, default="SCHEDULED")
    suppression_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    attempt_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    max_attempts: Mapped[int] = mapped_column(Integer, nullable=False, default=3)
    next_retry_at_utc: Mapped[str | None] = mapped_column(Text, nullable=True)
    external_message_id: Mapped[str | None] = mapped_column(Text, nullable=True)
    last_error_code: Mapped[str | None] = mapped_column(Text, nullable=True)
    last_error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    scheduled_at_utc: Mapped[str] = mapped_column(Text, nullable=False)
    sent_at_utc: Mapped[str | None] = mapped_column(Text, nullable=True)
    confirmed_at_utc: Mapped[str | None] = mapped_column(Text, nullable=True)
    read_at_utc: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at_utc: Mapped[str] = mapped_column(Text, nullable=False)


class OutboxEventModel(Base):
    __tablename__ = "outbox_events"
    __table_args__ = (
        CheckConstraint("environment IN ('mock', 'prod')", name="outbox_env"),
        CheckConstraint(
            "status IN ('PENDING', 'PROCESSING', 'PROCESSED', 'RETRY_SCHEDULED', 'DEAD_LETTER')",
            name="outbox_status",
        ),
        UniqueConstraint("event_id", name="uq_outbox_event_id"),
        UniqueConstraint("environment", "idempotency_key", name="uq_outbox_idempotency"),
        Index("ix_outbox_dispatch", "status", "next_retry_at_utc", "sequence_id"),
        Index("ix_outbox_agg", "aggregate_key", "sequence_id"),
    )

    sequence_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    event_id: Mapped[str] = mapped_column(Text, nullable=False)
    environment: Mapped[str] = mapped_column(Text, nullable=False)
    event_type: Mapped[str] = mapped_column(Text, nullable=False)
    schema_version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    aggregate_key: Mapped[str] = mapped_column(Text, nullable=False)
    idempotency_key: Mapped[str] = mapped_column(Text, nullable=False)
    source: Mapped[str] = mapped_column(Text, nullable=False)
    correlation_id: Mapped[str | None] = mapped_column(Text, nullable=True)
    payload_json: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(Text, nullable=False, default="PENDING")
    retry_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    max_retries: Mapped[int] = mapped_column(Integer, nullable=False, default=5)
    locked_until_utc: Mapped[str | None] = mapped_column(Text, nullable=True)
    next_retry_at_utc: Mapped[str | None] = mapped_column(Text, nullable=True)
    last_error: Mapped[str | None] = mapped_column(Text, nullable=True)
    occurred_at_utc: Mapped[str] = mapped_column(Text, nullable=False)
    created_at_utc: Mapped[str] = mapped_column(Text, nullable=False)
    processed_at_utc: Mapped[str | None] = mapped_column(Text, nullable=True)


class OutboxProcessedConsumerModel(Base):
    __tablename__ = "outbox_processed_consumers"
    __table_args__ = (Index("ix_outbox_consumed_time", "processed_at_utc"),)

    consumer_name: Mapped[str] = mapped_column(Text, primary_key=True)
    event_id: Mapped[str] = mapped_column(
        Text, ForeignKey("outbox_events.event_id", ondelete="CASCADE"), primary_key=True
    )
    processed_at_utc: Mapped[str] = mapped_column(Text, nullable=False)
