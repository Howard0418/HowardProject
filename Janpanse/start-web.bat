@echo off
chcp 65001 >nul
echo ================================================
echo   ことのは JLPT - 網頁版啟動工具（支援區網平板連線）
echo ================================================
echo.
cd /d "%~dp0"
echo 啟動後請用瀏覽器開啟 http://localhost:5173/
echo 或用同一 Wi-Fi 的平板／手機開啟下方顯示的 Network 網址。
echo.
call npm run dev -- --host
pause
