@echo off
setlocal
set "SCRIPT_DIR=%~dp0"
if exist "%SCRIPT_DIR%backend\.venv\Scripts\pythonw.exe" (
    start "" "%SCRIPT_DIR%backend\.venv\Scripts\pythonw.exe" "%SCRIPT_DIR%desktop_agent\control_hub.py"
) else (
    start "" "%SCRIPT_DIR%backend\.venv\Scripts\python.exe" "%SCRIPT_DIR%desktop_agent\control_hub.py"
)
