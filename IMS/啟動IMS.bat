@echo off
chcp 65001 >nul
setlocal
set "SCRIPT_DIR=%~dp0"
where pwsh >nul 2>&1
if %ERRORLEVEL%==0 (
    pwsh -NoProfile -ExecutionPolicy Bypass -File "%SCRIPT_DIR%scripts\ims-launcher.ps1" -Action start
) else (
    powershell -NoProfile -ExecutionPolicy Bypass -File "%SCRIPT_DIR%scripts\ims-launcher.ps1" -Action start
)
if %ERRORLEVEL% NEQ 0 (
    echo.
    pause
    exit /b %ERRORLEVEL%
)
timeout /t 3 >nul
