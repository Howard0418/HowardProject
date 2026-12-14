<#
.SYNOPSIS
    Execute WAL-safe SQLite online backup using MOD-21 BackupRestoreService (excludes all secrets).
#>
param(
    [ValidateSet("mock", "prod")]
    [string]$Environment = "mock",
    [string]$BackupDir = "backups"
)

$ErrorActionPreference = "Stop"
$RepoRoot = Split-Path -Parent $PSScriptRoot
$Python = Join-Path $RepoRoot "backend\.venv\Scripts\python.exe"
$DbPath = Join-Path $RepoRoot "data\ims_$Environment.db"
$OutDir = Join-Path $RepoRoot $BackupDir

if (-not (Test-Path $DbPath)) {
    throw "找不到資料庫檔案：$DbPath"
}

$PyCode = @"
from pathlib import Path
from ims.application.backup import BackupRestoreService
svc = BackupRestoreService(environment='$Environment')
art = svc.create_backup(Path(r'$DbPath'), Path(r'$OutDir'), trigger_mode='SCRIPT')
print(f'BACKUP_OK file={art.file_name} sha256={art.sha256_checksum} size={art.file_size_bytes} secrets={art.contains_secrets}')
"@

& $Python -c $PyCode
