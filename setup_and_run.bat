@echo off
setlocal EnableExtensions EnableDelayedExpansion
title LOOTBOX JR - Auto Installer & Launcher
cd /d "%~dp0"

echo.
echo ============================================================
echo   LOOTBOX JR (rayzien/lootboxJR) - Setup ^& Runner
echo ============================================================
echo.

set "PY_EXE="
set "VENV_PY=%~dp0.venv\Scripts\python.exe"

if exist "%VENV_PY%" (
    "%VENV_PY%" -c "import sys; raise SystemExit(0 if sys.version_info >= (3, 10) else 1)" >nul 2>&1
    if not errorlevel 1 set "PY_EXE=%VENV_PY%"
)

if not defined PY_EXE (
    for %%P in (
        "py -3"
        "python"
        "%LocalAppData%\Programs\Python\Python313\python.exe"
        "%LocalAppData%\Programs\Python\Python312\python.exe"
        "%LocalAppData%\Programs\Python\Python311\python.exe"
    ) do (
        if not defined PY_EXE (
            %%~P -c "import sys; raise SystemExit(0 if sys.version_info >= (3, 10) else 1)" >nul 2>&1
            if not errorlevel 1 set "PY_EXE=%%~P"
        )
    )
)

if not defined PY_EXE (
    echo [SETUP] Python 3.10+ not found. Attempting install via winget...
    where winget >nul 2>&1
    if not errorlevel 1 (
        winget install -e --id Python.Python.3.12 --scope user --silent --accept-package-agreements --accept-source-agreements
    )
    if exist "%LocalAppData%\Programs\Python\Python312\python.exe" (
        set "PY_EXE=%LocalAppData%\Programs\Python\Python312\python.exe"
    )
)

if not defined PY_EXE (
    echo [!] Python 3.10+ could not be installed automatically. Install from https://www.python.org/downloads/
    pause
    exit /b 1
)

echo [OK] Using Python: %PY_EXE%
if /i "%~1"=="--setup" (
    call %PY_EXE% "%~dp0setup_wizard.py"
) else if not exist "%~dp0.env" if not exist "%~dp0config.txt" (
    call %PY_EXE% "%~dp0setup_wizard.py"
)

echo [BOOT] Launching LOOTBOX JR...
call %PY_EXE% "%~dp0main.py"
endlocal
