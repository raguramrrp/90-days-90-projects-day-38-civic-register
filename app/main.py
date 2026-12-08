"""FastAPI application entrypoint for CIVIC REGISTER."""

from __future__ import annotations

import asyncio
from contextlib import asynccontextmanager, suppress
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.api import admin, alerts, articles, auth, districts, health, intelligence, live
from app.config import get_settings
from app.database.seed_reference import seed_reference_data
from app.database.session import SessionLocal, init_db
from app.ingestion.pipeline import ingest_all_enabled_sources
from app.web import router as web_router
from app.web.router import _base_context, templates

STATIC_DIR = Path(__file__).resolve().parent / "web" / "static"


async def _background_ingestion_loop() -> None:
    """Periodically check due RSS/API sources in the background."""
    await asyncio.sleep(5)
    while True:
        try:
            db = SessionLocal()
            try:
                await asyncio.to_thread(ingest_all_enabled_sources, db, "scheduler", True)
            finally:
                db.close()
        except Exception:
            pass
        await asyncio.sleep(120)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_db()
    db = SessionLocal()
    try:
        seed_reference_data(db)
    finally:
        db.close()

    worker_task = None
    settings = get_settings()
    if settings.ingestion_enabled and settings.app_env != "test":
        worker_task = asyncio.create_task(_background_ingestion_loop())

    try:
        yield
    finally:
        if worker_task:
            worker_task.cancel()
            with suppress(asyncio.CancelledError):
                await worker_task


def create_app() -> FastAPI:
    """Construct and configure the FastAPI application."""
    settings = get_settings()
    application = FastAPI(
        title=settings.app_name,
        description="State, National & Global News Intelligence Platform",
        version="1.0.0",
        lifespan=lifespan,
    )

    application.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")

    application.include_router(health.router)
    application.include_router(articles.router)
    application.include_router(districts.router)
    application.include_router(intelligence.router)
    application.include_router(live.router)
    application.include_router(auth.router)
    application.include_router(alerts.router)
    application.include_router(admin.router)
    application.include_router(web_router.router)

    @application.exception_handler(StarletteHTTPException)
    async def custom_http_error(request: Request, exc: StarletteHTTPException):
        if request.url.path.startswith("/api/"):
            from fastapi.responses import JSONResponse

            return JSONResponse({"detail": exc.detail}, status_code=exc.status_code)
        if exc.status_code == 404:
            db = SessionLocal()
            try:
                ctx = _base_context(request, db, None, active_nav="latest")
                return templates.TemplateResponse(request, "404.html", ctx, status_code=404)
            finally:
                db.close()
        return HTMLResponse(f"<h1>Error {exc.status_code}</h1><p>{exc.detail}</p>", status_code=exc.status_code)

    return application


app = create_app()
