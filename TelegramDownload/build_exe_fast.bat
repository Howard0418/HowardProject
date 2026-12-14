@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo Building fast-start folder edition (dist\TelegramVideoDownloader)...
".\.venv\Scripts\pyinstaller.exe" --noconfirm --clean --noconsole --onedir --icon=app.ico --name=TelegramVideoDownloader --add-data "static;static" --add-data "app.ico;." --collect-data zhconv --hidden-import pystray._win32 --hidden-import uvicorn.logging --hidden-import uvicorn.loops.auto --hidden-import uvicorn.protocols.http.auto desktop_app.py

if %errorlevel% neq 0 (
  echo Build failed!
  pause
  exit /b 1
)

echo.
echo Build complete: dist\TelegramVideoDownloader\TelegramVideoDownloader.exe
pause
