@echo off
chcp 65001 >nul
echo ================================================
echo   ことのは JLPT - Android APK 一鍵打包工具
echo ================================================
echo.
echo 開始編譯 Android Release APK（首次或大改版可能需要數分鐘，請耐心等候）...
cd /d "%~dp0flutter_app"
call flutter build apk --release

if %errorlevel% equ 0 (
    echo.
    echo ================================================
    echo   打包成功！APK 檔案位置：
    echo   %~dp0flutter_app\build\app\outputs\flutter-apk\app-release.apk
    echo ================================================
    explorer "%~dp0flutter_app\build\app\outputs\flutter-apk"
) else (
    echo.
    echo [錯誤] 打包失敗，請查看上方錯誤訊息。
)

echo.
pause
