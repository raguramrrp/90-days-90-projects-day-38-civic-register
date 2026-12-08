@echo off
setlocal
cd /d "%~dp0"

if not exist ".venv\Scripts\python.exe" (
    echo [ERROR] Virtual environment not found. Please run setup.bat first.
    pause
    exit /b 1
)

if not exist ".env" (
    copy ".env.example" ".env" >nul
)

echo Initializing database schema and reference directory...
".venv\Scripts\python.exe" -m app.cli init-db
if errorlevel 1 (
    echo [ERROR] Database startup failed.
    pause
    exit /b 1
)

echo.
echo ============================================================
echo Starting CIVIC REGISTER at http://127.0.0.1:8000
echo Press Ctrl+C to stop the server.
echo (Optional Streamlit Workbench: .venv\Scripts\streamlit.exe run streamlit_app\app.py)
echo ============================================================
echo.

".venv\Scripts\uvicorn.exe" app.main:app --host 127.0.0.1 --port 8000
if errorlevel 1 (
    echo [ERROR] Application exited unexpectedly.
    pause
    exit /b 1
)
exit /b 0
