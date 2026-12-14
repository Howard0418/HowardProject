"""Integration tests for MOD-21 SQLite WAL Online Backup, Tamper Detection & Clean Restore (TASK-042)."""

from __future__ import annotations

import sqlite3
from pathlib import Path

import pytest
from sqlalchemy import select

from ims.application.backup import BackupIntegrityError, BackupRestoreService
from ims.infrastructure.persistence.database import Base, build_sqlite_engine, create_session_factory
from ims.infrastructure.persistence.models.system import AuditLogModel, BackupRecordModel, SystemSettingModel


def test_wal_online_backup_tamper_rejection_and_clean_restore(tmp_path: Path) -> None:
    db_path = tmp_path / "live" / "ims_mock.db"
    backup_dir = tmp_path / "backups"
    engine = build_sqlite_engine(db_path)
    Base.metadata.create_all(engine)
    SessionLocal = create_session_factory(engine)

    # Seed realistic rows while WAL connection is open (simulating active writes)
    with SessionLocal() as db:
        db.add(
            SystemSettingModel(
                setting_key="theme",
                category="UI",
                value_json='"dark"',
                updated_at_utc="2026-12-03T08:00:00Z",
            )
        )
        db.add(
            SystemSettingModel(
                setting_key="budget_twd",
                category="COST",
                value_json="0",
                updated_at_utc="2026-12-03T08:00:00Z",
            )
        )
        db.commit()

    # Keep an active reader/writer WAL connection open during online backup
    svc = BackupRestoreService(environment="mock", schema_revision="39233e60b391")
    with SessionLocal() as db:
        artifact = svc.create_backup(db_path, backup_dir, db_session=db, trigger_mode="MANUAL")
        db.commit()

        rec = db.execute(select(BackupRecordModel).where(BackupRecordModel.id == artifact.backup_id)).scalar_one()
        assert rec.contains_secrets == 0
        assert rec.sha256_checksum == artifact.sha256_checksum
        assert artifact.contains_secrets is False
        audits = db.execute(select(AuditLogModel).where(AuditLogModel.category == "BACKUP")).scalars().all()
        assert len(audits) == 1

    # Restore into a brand-new clean directory and verify 100% data consistency
    clean_restore_db = tmp_path / "clean_restore" / "ims_mock.db"
    res = svc.restore_backup(artifact.file_path, artifact.sha256_checksum, clean_restore_db)
    assert res.safety_snapshot_path is None  # clean target had no pre-existing DB

    conn = sqlite3.connect(str(clean_restore_db))
    try:
        rows = conn.execute("SELECT setting_key, value_json FROM system_settings ORDER BY setting_key").fetchall()
        assert rows == [("budget_twd", "0"), ("theme", '"dark"')]
    finally:
        conn.close()

    # Restore over an existing DB automatically creates a PRE_RESTORE_SAFETY snapshot
    res_overwrite = svc.restore_backup(
        artifact.file_path,
        artifact.sha256_checksum,
        clean_restore_db,
        safety_snapshot_dir=tmp_path / "safety",
    )
    assert res_overwrite.safety_snapshot_path is not None
    assert res_overwrite.safety_snapshot_path.is_file()

    # Tamper with 1 byte of backup file -> restore MUST reject with BackupIntegrityError
    tampered = tmp_path / "backups" / "tampered.sqlite3"
    raw = bytearray(artifact.file_path.read_bytes())
    raw[-1] ^= 0xFF
    tampered.write_bytes(bytes(raw))
    with pytest.raises(BackupIntegrityError):
        svc.restore_backup(tampered, artifact.sha256_checksum, clean_restore_db)

    # Schema revision mismatch MUST also be rejected
    with pytest.raises(BackupIntegrityError):
        svc.restore_backup(
            artifact.file_path,
            artifact.sha256_checksum,
            clean_restore_db,
            expected_schema_revision="wrong_revision",
        )

    engine.dispose()
