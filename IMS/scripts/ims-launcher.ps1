<#
.SYNOPSIS
    IMS 一鍵啟動／停止管理程式（本機 127.0.0.1、MOCK 安全唯讀模式）
#>
param(
    [ValidateSet("start", "stop", "status")]
    [string]$Action = "start",
    [int]$PreferredPort = 8010
)

$ErrorActionPreference = "Stop"
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8

$RepoRoot = Split-Path -Parent $PSScriptRoot
$DataDir = Join-Path $RepoRoot "data"
$LogDir = Join-Path $RepoRoot "logs"
$PidFile = Join-Path $DataDir "ims_launcher.pid"
$UrlFile = Join-Path $DataDir "ims_launcher.url"
$StdoutLog = Join-Path $LogDir "ims-launcher.out.log"
$StderrLog = Join-Path $LogDir "ims-launcher.err.log"
$PythonExe = Join-Path $RepoRoot "backend\.venv\Scripts\python.exe"
$DistIndex = Join-Path $RepoRoot "frontend\dist\index.html"

function Get-RunningImsProcess {
    if (-not (Test-Path $PidFile)) {
        return $null
    }
    $rawPid = (Get-Content $PidFile -ErrorAction SilentlyContinue | Select-Object -First 1).Trim()
    if (-not ($rawPid -match '^\d+$')) {
        return $null
    }
    $proc = Get-Process -Id ([int]$rawPid) -ErrorAction SilentlyContinue
    if ($null -eq $proc) {
        return $null
    }
    return $proc
}

function Find-FreePort {
    param([int]$StartPort = 8010, [int]$EndPort = 8025)
    for ($p = $StartPort; $p -le $EndPort; $p++) {
        $listener = $null
        try {
            $listener = [System.Net.Sockets.TcpListener]::new([System.Net.IPAddress]::Loopback, $p)
            $listener.Start()
            $listener.Stop()
            return $p
        } catch {
            if ($null -ne $listener) {
                try { $listener.Stop() } catch {}
            }
        }
    }
    throw "找不到可用的本機連接埠（$StartPort-$EndPort 均被佔用）。"
}

function Test-HealthReady {
    param([string]$BaseUrl)
    try {
        $res = Invoke-RestMethod -Uri "$BaseUrl/api/v1/health/live" -TimeoutSec 2 -ErrorAction Stop
        return ($res.status -eq "ok")
    } catch {
        return $false
    }
}

if ($Action -eq "status") {
    $proc = Get-RunningImsProcess
    if ($null -ne $proc) {
        $url = if (Test-Path $UrlFile) { (Get-Content $UrlFile -First 1).Trim() } else { "http://127.0.0.1:$PreferredPort" }
        Write-Host "[IMS] 運行中 (PID=$($proc.Id))：$url" -ForegroundColor Green
    } else {
        Write-Host "[IMS] 目前未執行。" -ForegroundColor Yellow
    }
    exit 0
}

if ($Action -eq "stop") {
    $proc = Get-RunningImsProcess
    if ($null -eq $proc) {
        Remove-Item $PidFile, $UrlFile -ErrorAction SilentlyContinue
        Write-Host "[IMS] 目前沒有由啟動器執行的 IMS 服務。" -ForegroundColor Yellow
        exit 0
    }
    Write-Host "[IMS] 正在停止 IMS 服務 (PID=$($proc.Id))..." -ForegroundColor Cyan
    Stop-Process -Id $proc.Id -Force -ErrorAction SilentlyContinue
    Start-Sleep -Milliseconds 600
    Remove-Item $PidFile, $UrlFile -ErrorAction SilentlyContinue
    Write-Host "[IMS] IMS 服務已安全停止。" -ForegroundColor Green
    exit 0
}

# Action = start
if (-not (Test-Path $PythonExe)) {
    throw "找不到後端虛擬環境：$PythonExe`n請先確認 backend\.venv 已建置完成。"
}

New-Item -ItemType Directory -Force -Path $DataDir, $LogDir | Out-Null

# Check if already running
$existing = Get-RunningImsProcess
if ($null -ne $existing) {
    $existingUrl = if (Test-Path $UrlFile) { (Get-Content $UrlFile -First 1).Trim() } else { "http://127.0.0.1:$PreferredPort" }
    Write-Host "[IMS] 偵測到 IMS 已在背景運行中 (PID=$($existing.Id))：$existingUrl" -ForegroundColor Green
    Write-Host "[IMS] 直接為您開啟瀏覽器..." -ForegroundColor Cyan
    Start-Process $existingUrl
    exit 0
}

# Build frontend automatically only if dist/index.html is missing
if (-not (Test-Path $DistIndex)) {
    Write-Host "[IMS] 偵測到尚未建置前端畫面，正在自動執行 npm run build..." -ForegroundColor Yellow
    Push-Location (Join-Path $RepoRoot "frontend")
    try {
        & npm run build
    } finally {
        Pop-Location
    }
}

$port = Find-FreePort -StartPort $PreferredPort -EndPort ($PreferredPort + 15)
$baseUrl = "http://127.0.0.1:$port"

Write-Host "==========================================================" -ForegroundColor Cyan
Write-Host "  IMS 個人投資監控系統 一鍵啟動器（MOCK 安全唯讀模式）" -ForegroundColor Cyan
Write-Host "==========================================================" -ForegroundColor Cyan
Write-Host "[IMS] 啟動位址：$baseUrl（僅綁定本機 127.0.0.1）"

$env:IMS_ENV = "mock"
$env:IMS_BIND_HOST = "127.0.0.1"
$env:IMS_BIND_PORT = "$port"

$proc = Start-Process `
    -FilePath $PythonExe `
    -ArgumentList "-m", "uvicorn", "ims.main:app", "--host", "127.0.0.1", "--port", "$port" `
    -WorkingDirectory $RepoRoot `
    -WindowStyle Hidden `
    -RedirectStandardOutput $StdoutLog `
    -RedirectStandardError $StderrLog `
    -PassThru

Set-Content -Path $PidFile -Value "$($proc.Id)" -Encoding ASCII
Set-Content -Path $UrlFile -Value $baseUrl -Encoding ASCII

Write-Host "[IMS] 等待服務就緒中..." -NoNewline
$ready = $false
for ($i = 0; $i -lt 30; $i++) {
    Start-Sleep -Milliseconds 500
    if ($proc.HasExited) {
        break
    }
    if (Test-HealthReady -BaseUrl $baseUrl) {
        $ready = $true
        break
    }
    Write-Host "." -NoNewline
}
Write-Host ""

if (-not $ready) {
    Remove-Item $PidFile, $UrlFile -ErrorAction SilentlyContinue
    Write-Host "[IMS] 啟動失敗，請查看錯誤紀錄：$StderrLog" -ForegroundColor Red
    if (Test-Path $StderrLog) {
        Get-Content $StderrLog -Tail 20
    }
    exit 1
}

Write-Host "[IMS] 啟動成功！(PID=$($proc.Id))" -ForegroundColor Green
Write-Host "[IMS] 瀏覽器網址：$baseUrl" -ForegroundColor Green
Write-Host "[IMS] 日誌檔案：$StdoutLog"
Write-Host "[IMS] 如需關閉系統，請雙擊專案資料夾內的「停止IMS.bat」。" -ForegroundColor Yellow

Start-Process $baseUrl
