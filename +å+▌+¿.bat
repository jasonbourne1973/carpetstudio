@echo off
chcp 65001 >nul
setlocal
cd /d "%~dp0"

echo ================================================================
echo   نصب قابلیت‌های جدید استودیو فرش
echo ================================================================
echo.

set "PY="
py -3.14 --version >nul 2>&1 && set "PY=py -3.14"
if not defined PY py --version >nul 2>&1 && set "PY=py"
if not defined PY python --version >nul 2>&1 && set "PY=python"

if not defined PY (
    echo [خطا] پایتون پیدا نشد.
    pause
    exit /b 1
)

%PY% "نصب.py"

echo.
pause
