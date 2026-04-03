@echo off
REM Запуск WSL + налаштування can_demo (див. open_wsl_can_demo.ps1)
cd /d "%~dp0"
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0open_wsl_can_demo.ps1"
exit /b %ERRORLEVEL%
