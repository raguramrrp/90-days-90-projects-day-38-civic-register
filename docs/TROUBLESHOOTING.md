# Troubleshooting Guide

## 1. Homepage Shows "No News Dispatches Ingested Yet"
- **Cause**: Initial database has reference tables seeded, but RSS ingestion has not run yet (or the machine is offline).
- **Fix**: Ensure internet connectivity and run `.\.venv\Scripts\python.exe -m app.cli ingest-once` or click **Fetch Updates Now** on `/live`.

## 2. Port 8000 Already in Use
- **Fix**: Start Uvicorn on an alternate port:
  ```powershell
  .\.venv\Scripts\uvicorn.exe app.main:app --host 127.0.0.1 --port 8010
  ```

## 3. PostgreSQL Connection Refused
- **Cause**: `DATABASE_URL` in `.env` points to PostgreSQL while the local PostgreSQL service is stopped.
- **Fix**: Start the PostgreSQL service (or `docker compose up -d postgres`), or revert `DATABASE_URL` in `.env` to `sqlite:///./data/civic_register.db`.

## 4. Playwright Browser Launch Error
- **Fix**: Install Chromium for Playwright:
  ```powershell
  .\.venv\Scripts\playwright.exe install chromium
  ```
