# Quick Start Guide (Windows)

## Method 1: Automated Setup & Launch

1. Open Command Prompt or PowerShell in the project root directory.
2. Run setup (creates `.venv`, installs dependencies, copies `.env`, runs migrations, seeds 38 Tamil Nadu districts and default public RSS sources):
   ```bat
   setup.bat
   ```
3. Launch the web platform:
   ```bat
   run.bat
   ```
4. Open `http://127.0.0.1:8000` in your browser.

## Method 2: Manual Setup

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
copy .env.example .env
alembic upgrade head
python -m app.cli init-db
python -m app.cli ingest-once
uvicorn app.main:app --host 127.0.0.1 --port 8000
```

## Optional Streamlit Intelligence Workbench

```powershell
.\.venv\Scripts\streamlit.exe run streamlit_app\app.py
```

## PostgreSQL Setup (Optional Production Mode)

1. Ensure PostgreSQL is running and create database `civic_register`.
2. Update `DATABASE_URL` in `.env`:
   ```env
   DATABASE_URL=postgresql+psycopg://postgres:your_password@127.0.0.1:5432/civic_register
   ```
3. Run `alembic upgrade head` and `python -m app.cli init-db`.
   Alternatively, run `docker compose up --build`.
