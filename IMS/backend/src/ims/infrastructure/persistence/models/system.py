"""System, Auth, Audit, Backup & Connection State ORM Models (6 tables)."""

from __future__ import annotations

from sqlalchemy import CheckConstraint, ForeignKey, Index, Integer, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from ims.infrastructure.persistence.database import Base


class UserModel(Base):
    __tablename__ = "users"
    __table_args__ = (
        UniqueConstraint("username", name="uq_users_username"),
        CheckConstraint("is_active IN (0, 1)", name="users_is_active"),
        CheckConstraint("failed_login_attempts >= 0", name="users_failed_attempts"),
        Index("ix_users_username", "username"),
    )

    id: Mapped[str] = mapped_column(Text, primary_key=True)
    username: Mapped[str] = mapped_column(Text, nullable=False)
    password_hash: Mapped[str] = mapped_column(Text, nullable=False)
    is_active: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    failed_login_attempts: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    locked_until_utc: Mapped[str | None] = mapped_column(Text, nullable=True)
    last_login_at_utc: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at_utc: Mapped[str] = mapped_column(Text, nullable=False)
    updated_at_utc: Mapped[str] = mapped_column(Text, nullable=False)


class UserSessionModel(Base):
    __tablename__ = "user_sessions"
    __table_args__ = (
        UniqueConstraint("session_token_hash", name="uq_user_sessions_token_hash"),
        Index("ix_user_sessions_user_active", "user_id", "revoked_at_utc", "expires_at_utc"),
    )

    id: Mapped[str] = mapped_column(Text, primary_key=True)
    user_id: Mapped[str] = mapped_column(Text, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    session_token_hash: Mapped[str] = mapped_column(Text, nullable=False)
    client_label: Mapped[str | None] = mapped_column(Text, nullable=True)
    ip_address: Mapped[str | None] = mapped_column(Text, nullable=True)
    last_seen_at_utc: Mapped[str] = mapped_column(Text, nullable=False)
    expires_at_utc: Mapped[str] = mapped_column(Text, nullable=False)
    revoked_at_utc: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at_utc: Mapped[str] = mapped_column(Text, nullable=False)


class SystemSettingModel(Base):
    __tablename__ = "system_settings"
    __table_args__ = (Index("ix_system_settings_category", "category"),)

    setting_key: Mapped[str] = mapped_column(Text, primary_key=True)
    category: Mapped[str] = mapped_column(Text, nullable=False)
    value_json: Mapped[str] = mapped_column(Text, nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    updated_by: Mapped[str | None] = mapped_column(Text, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    updated_at_utc: Mapped[str] = mapped_column(Text, nullable=False)


class AuditLogModel(Base):
    __tablename__ = "audit_logs"
    __table_args__ = (
        CheckConstraint("environment IN ('mock', 'prod')", name="audit_logs_env"),
        Index("ix_audit_time_cat", "occurred_at_utc", "category"),
        Index("ix_audit_resource", "resource_type", "resource_id"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    environment: Mapped[str] = mapped_column(Text, nullable=False)
    actor_type: Mapped[str] = mapped_column(Text, nullable=False)
    actor_user_id: Mapped[str | None] = mapped_column(Text, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    category: Mapped[str] = mapped_column(Text, nullable=False)
    action: Mapped[str] = mapped_column(Text, nullable=False)
    resource_type: Mapped[str | None] = mapped_column(Text, nullable=True)
    resource_id: Mapped[str | None] = mapped_column(Text, nullable=True)
    result: Mapped[str] = mapped_column(Text, nullable=False)
    details_masked_json: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    occurred_at_utc: Mapped[str] = mapped_column(Text, nullable=False)


class BackupRecordModel(Base):
    __tablename__ = "backup_records"
    __table_args__ = (
        CheckConstraint("environment IN ('mock', 'prod')", name="backup_records_env"),
        CheckConstraint("contains_secrets = 0", name="backup_no_secrets"),
        CheckConstraint("is_encrypted IN (0, 1)", name="backup_is_encrypted"),
        Index("ix_backup_time_type", "environment", "operation_type", "started_at_utc"),
    )

    id: Mapped[str] = mapped_column(Text, primary_key=True)
    environment: Mapped[str] = mapped_column(Text, nullable=False)
    operation_type: Mapped[str] = mapped_column(Text, nullable=False)
    trigger_mode: Mapped[str] = mapped_column(Text, nullable=False)
    file_name: Mapped[str] = mapped_column(Text, nullable=False)
    schema_revision: Mapped[str] = mapped_column(Text, nullable=False)
    file_size_bytes: Mapped[int | None] = mapped_column(Integer, nullable=True)
    sha256_checksum: Mapped[str | None] = mapped_column(Text, nullable=True)
    is_encrypted: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    contains_secrets: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    status: Mapped[str] = mapped_column(Text, nullable=False)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    initiated_by: Mapped[str | None] = mapped_column(Text, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    started_at_utc: Mapped[str] = mapped_column(Text, nullable=False)
    completed_at_utc: Mapped[str | None] = mapped_column(Text, nullable=True)


class ApiConnectionStateModel(Base):
    __tablename__ = "api_connection_states"
    __table_args__ = (
        CheckConstraint("environment IN ('mock', 'prod')", name="api_conn_env"),
        UniqueConstraint("environment", "component_key", name="uq_conn_state_comp"),
        Index("ix_conn_state_status", "status", "next_reconnect_at_utc"),
    )

    id: Mapped[str] = mapped_column(Text, primary_key=True)
    environment: Mapped[str] = mapped_column(Text, nullable=False)
    component_key: Mapped[str] = mapped_column(Text, nullable=False)
    component_type: Mapped[str] = mapped_column(Text, nullable=False)
    broker_id: Mapped[str | None] = mapped_column(Text, ForeignKey("brokers.id", ondelete="CASCADE"), nullable=True)
    status: Mapped[str] = mapped_column(Text, nullable=False, default="DISCONNECTED")
    last_heartbeat_at_utc: Mapped[str | None] = mapped_column(Text, nullable=True)
    disconnected_since_utc: Mapped[str | None] = mapped_column(Text, nullable=True)
    consecutive_failures: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    next_reconnect_at_utc: Mapped[str | None] = mapped_column(Text, nullable=True)
    last_error_code: Mapped[str | None] = mapped_column(Text, nullable=True)
    last_error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    updated_at_utc: Mapped[str] = mapped_column(Text, nullable=False)
