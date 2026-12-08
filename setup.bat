@echo off
setlocal enabledelayedexpansion
cd /d "%~dp0"

echo ============================================================
echo CIVIC REGISTER - Windows Setup
echo ============================================================

where python >nul 2>&1
if errorlevel 1 (
    echo [ERROR] Python is not installed or not on PATH. Please install Python 3.11+ and retry.
    exit /b 1
)

python --version

if not exist ".venv\Scripts\python.exe" (
    echo Creating project virtual environment in .venv...
    python -m venv .venv
    if errorlevel 1 (
        echo [ERROR] Failed to create virtual environment.
        exit /b 1
    )
)

echo Upgrading pip and installing dependencies...
".venv\Scripts\python.exe" -m pip install --upgrade pip
".venv\Scripts\python.exe" -m pip install -r requirements.txt
if errorlevel 1 (
    echo [ERROR] Dependency installation failed.
    exit /b 1
)

if not exist "data" mkdir data
if not exist "screenshots" mkdir screenshots

if not exist ".env" (
    echo Creating .env from .env.example...
    copy ".env.example" ".env" >nul
) else (
    echo Preserving existing .env file.
)

echo Running database migrations and seeding reference data...
".venv\Scripts\alembic.exe" upgrade head
if errorlevel 1 (
    echo [WARN] Alembic migration reported an issue; running schema initializer fallback...
)
".venv\Scripts\python.exe" -m app.cli init-db
if errorlevel 1 (
    echo [ERROR] Database initialization failed.
    exit /b 1
)

echo.
echo [SUCCESS] Setup complete.
echo Next step: run "run.bat" to start CIVIC REGISTER at http://127.0.0.1:8000
echo Optional: run "test.bat" to execute the automated test suite.
exit /b 0
