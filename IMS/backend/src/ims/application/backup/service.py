"""MOD-21 SQLite WAL Online Backup, SHA-256 Verification & Safe Restore Service."""

from __future__ import annotations

import hashlib
import sqlite3
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

from sqlalchemy.orm import Session

from ims.application.audit import AuditLogService
from ims.infrastructure.persistence.models.system import BackupRecordModel


class BackupIntegrityError(Exception):
    """Raised when backup checksum, SQLite integrity, or schema revision verification fails."""


@dataclass(frozen=True)
class BackupArtifact:
    backup_id: str
    file_path: Path
    file_name: str
    sha256_checksum: str
    file_size_bytes: int
    schema_revision: str
    contains_secrets: bool = False


@dataclass(frozen=True)
class RestoreResult:
    restored_path: Path
    verified_sha256: str
    safety_snapshot_path: Path | None


def compute_sha256(file_path: Path) -> str:
    h = hashlib.sha256()
    with file_path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def sqlite_integrity_ok(db_path: Path) -> bool:
    conn = sqlite3.connect(str(db_path))
    try:
        row = conn.execute("PRAGMA integrity_check;").fetchone()
        return bool(row and row[0] == "ok")
    finally:
        conn.close()


def _online_sqlite_copy(source_db: Path, dest_db: Path) -> None:
    """Perform consistent WAL-safe online copy using SQLite Backup API."""
    dest_db.parent.mkdir(parents=True, exist_ok=True)
    src = sqlite3.connect(str(source_db), timeout=10.0)
    dst = sqlite3.connect(str(dest_db), timeout=10.0)
    try:
        src.backup(dst)
    finally:
        dst.close()
        src.close()


class BackupRestoreService:
    """SQLite WAL Online Backup & Controlled Restore (strictly excludes OS Credential Manager secrets)."""

    def __init__(
        self,
        *,
        environment: str = "mock",
        schema_revision: str = "39233e60b391",
    ) -> None:
        if environment not in {"mock", "prod"}:
            raise ValueError(f"Unsupported environment: {environment}")
        self._env = environment
        self._schema_revision = schema_revision

    def create_backup(
        self,
        source_db_path: Path,
        backup_dir: Path,
        *,
        db_session: Session | None = None,
        trigger_mode: str = "MANUAL",
        operation_type: str = "BACKUP",
        initiated_by: str | None = None,
    ) -> BackupArtifact:
        if not source_db_path.is_file():
            raise FileNotFoundError(f"Source database does not exist: {source_db_path}")

        started_at = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
        backup_id = f"bkp-{uuid4().hex[:10]}"
        stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        prefix = "pre_restore_safety" if operation_type == "PRE_RESTORE_SAFETY" else f"ims_{self._env}"
        file_name = f"{prefix}_{stamp}_{backup_id[-6:]}.sqlite3"
        dest_path = backup_dir / file_name

        _online_sqlite_copy(source_db_path, dest_path)
        if not sqlite_integrity_ok(dest_path):
            dest_path.unlink(missing_ok=True)
            raise BackupIntegrityError("Backup file failed PRAGMA integrity_check")

        digest = compute_sha256(dest_path)
        size_bytes = dest_path.stat().st_size
        completed_at = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")

        if db_session is not None:
            db_session.add(
                BackupRecordModel(
                    id=backup_id,
                    environment=self._env,
                    operation_type=operation_type,
                    trigger_mode=trigger_mode,
                    file_name=file_name,
                    schema_revision=self._schema_revision,
                    file_size_bytes=size_bytes,
                    sha256_checksum=digest,
                    is_encrypted=0,
                    contains_secrets=0,  # Hard guarantee: secrets live only in Windows Credential Manager
                    status="COMPLETED",
                    initiated_by=initiated_by,
                    started_at_utc=started_at,
                    completed_at_utc=completed_at,
                )
            )
            AuditLogService(db_session, environment=self._env).record(
                category="BACKUP",
                action=f"BACKUP_{operation_type}",
                result="SUCCESS",
                actor_type="USER" if initiated_by else "SYSTEM",
                actor_user_id=initiated_by,
                resource_type="BACKUP_FILE",
                resource_id=backup_id,
                details={"file_name": file_name, "sha256": digest, "contains_secrets": False},
            )
            db_session.flush()

        return BackupArtifact(
            backup_id=backup_id,
            file_path=dest_path,
            file_name=file_name,
            sha256_checksum=digest,
            file_size_bytes=size_bytes,
            schema_revision=self._schema_revision,
            contains_secrets=False,
        )

    def verify_backup(self, backup_path: Path, expected_sha256: str) -> str:
        if not backup_path.is_file():
            raise BackupIntegrityError(f"Backup file not found: {backup_path}")
        actual = compute_sha256(backup_path)
        if actual != expected_sha256:
            raise BackupIntegrityError("Backup SHA-256 checksum mismatch (file may be tampered or corrupted)")
        if not sqlite_integrity_ok(backup_path):
            raise BackupIntegrityError("Backup file failed SQLite integrity_check")
        return actual

    def restore_backup(
        self,
        backup_path: Path,
        expected_sha256: str,
        target_db_path: Path,
        *,
        safety_snapshot_dir: Path | None = None,
        expected_schema_revision: str | None = None,
    ) -> RestoreResult:
        if expected_schema_revision and expected_schema_revision != self._schema_revision:
            raise BackupIntegrityError(
                f"Schema revision mismatch: expected {self._schema_revision}, got {expected_schema_revision}"
            )
        verified_digest = self.verify_backup(backup_path, expected_sha256)

        safety_path: Path | None = None
        if target_db_path.is_file():
            snap_dir = safety_snapshot_dir or (target_db_path.parent / "safety_snapshots")
            safety_artifact = self.create_backup(
                target_db_path,
                snap_dir,
                trigger_mode="AUTO_PRE_RESTORE",
                operation_type="PRE_RESTORE_SAFETY",
            )
            safety_path = safety_artifact.file_path

        _online_sqlite_copy(backup_path, target_db_path)
        if not sqlite_integrity_ok(target_db_path):
            raise BackupIntegrityError("Restored database failed post-restore integrity_check")

        return RestoreResult(
            restored_path=target_db_path,
            verified_sha256=verified_digest,
            safety_snapshot_path=safety_path,
        )
