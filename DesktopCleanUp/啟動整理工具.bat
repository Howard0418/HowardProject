@echo off
chcp 65001 >nul
cd /d "%~dp0"
where pwsh >nul 2>nul
if %errorlevel%==0 (
    start "" pwsh -NoProfile -STA -WindowStyle Hidden -ExecutionPolicy Bypass -File "%~dp0FileOrganizerGUI.ps1"
) else (
    start "" powershell -NoProfile -STA -WindowStyle Hidden -ExecutionPolicy Bypass -File "%~dp0FileOrganizerGUI.ps1"
)
