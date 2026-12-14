<#
.SYNOPSIS
    Start IMS Core locally in strict MOCK & localhost-only mode (127.0.0.1).
.DESCRIPTION
    Does NOT modify Windows Firewall, does NOT install Windows Services, and never connects to real brokers.
#>
param(
    [int]$Port = 8010
)

$ErrorActionPreference = "Stop"
$RepoRoot = Split-Path -Parent $PSScriptRoot
$Uvicorn = Join-Path $RepoRoot "backend\.venv\Scripts\uvicorn.exe"

if (-not (Test-Path $Uvicorn)) {
    throw "找不到 Python 虛擬環境執行檔：$Uvicorn"
}

$env:IMS_ENV = "mock"
$env:IMS_BIND_HOST = "127.0.0.1"
$env:IMS_BIND_PORT = "$Port"

Write-Host "[IMS] Starting local Mock preview server at http://127.0.0.1:$Port (Read-Only, NT`$0)"
Set-Location $RepoRoot
& $Uvicorn ims.main:app --host 127.0.0.1 --port $Port
