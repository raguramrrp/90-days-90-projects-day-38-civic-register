"""Health and edition metadata endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.config import current_edition_label, current_ist_now
from app.database.models import Article, District, NewsSource
from app.database.session import get_db

router = APIRouter(prefix="/api", tags=["health"])


@router.get("/health")
def health_check(db: Session = Depends(get_db)) -> dict:
    """Verify database connectivity and return operational counts."""
    article_count = db.query(func.count(Article.id)).scalar() or 0
    district_count = db.query(func.count(District.id)).scalar() or 0
    source_count = db.query(func.count(NewsSource.id)).filter(NewsSource.is_enabled.is_(True)).scalar() or 0
    now = current_ist_now()
    return {
        "status": "ok",
        "edition": current_edition_label(now),
        "date_display": now.strftime("%a, %b %d, %Y").replace(" 0", " "),
        "articles": article_count,
        "districts": district_count,
        "enabled_sources": source_count,
    }
