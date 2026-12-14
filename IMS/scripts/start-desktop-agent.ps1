<#
.SYNOPSIS
    Start the User-Session Windows Desktop Notification Agent (solves Windows Service Session 0 isolation).
.DESCRIPTION
    Connects strictly to local loopback ws://127.0.0.1:<Port>/ws/v1/desktop-agent.
#>
param(
    [int]$Port = 8010,
    [string]$SecretRef = "ims:local:ipc:desktop_agent_secret"
)

$ErrorActionPreference = "Stop"
$RepoRoot = Split-Path -Parent $PSScriptRoot
$Python = Join-Path $RepoRoot "backend\.venv\Scripts\python.exe"
$AgentScript = Join-Path $RepoRoot "desktop_agent\agent.py"

if (-not (Test-Path $Python)) {
    throw "找不到 Python 執行檔：$Python"
}

Write-Host "[IMS Desktop Agent] Launching User-Session Toast Agent -> ws://127.0.0.1:$Port/ws/v1/desktop-agent"
Set-Location $RepoRoot
& $Python $AgentScript --url "ws://127.0.0.1:$Port/ws/v1/desktop-agent" --secret-ref $SecretRef
