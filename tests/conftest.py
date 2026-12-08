"""Shared isolated test fixtures for CIVIC REGISTER."""

from __future__ import annotations

import os
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker

os.environ["APP_ENV"] = "test"
os.environ["INGESTION_ENABLED"] = "false"

from app.database.models import Base  # noqa: E402
from app.database.seed_reference import seed_reference_data  # noqa: E402
from app.database.session import get_db  # noqa: E402
from app.main import create_app  # noqa: E402


@pytest.fixture()
def db_session(tmp_path: Path):
    """Provide an isolated SQLite session seeded with reference data."""
    db_file = tmp_path / "test_civic.db"
    eng = create_engine(f"sqlite:///{db_file.as_posix()}", connect_args={"check_same_thread": False}, future=True)

    @event.listens_for(eng, "connect")
    def _fk_on(dbapi_conn, _rec):
        cur = dbapi_conn.cursor()
        cur.execute("PRAGMA foreign_keys=ON")
        cur.close()

    Base.metadata.create_all(bind=eng)
    TestingSession = sessionmaker(bind=eng, autoflush=False, autocommit=False, expire_on_commit=False)
    session = TestingSession()
    seed_reference_data(session)
    try:
        yield session
    finally:
        session.close()
        eng.dispose()


@pytest.fixture()
def client(db_session):
    """FastAPI TestClient backed by isolated test database."""
    app = create_app()

    def _override_db():
        try:
            yield db_session
        finally:
            pass

    app.dependency_overrides[get_db] = _override_db
    with TestClient(app) as tc:
        yield tc
