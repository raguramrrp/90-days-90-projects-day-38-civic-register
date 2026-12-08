"""Tamil Nadu 38-district directory and grounded Leaflet map marker endpoints."""

from __future__ import annotations

from datetime import datetime, timedelta

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.database.models import Article, ArticleCategory, ArticleLocation, District
from app.database.session import get_db
from app.services.news_service import query_articles

router = APIRouter(prefix="/api", tags=["districts"])


@router.get("/districts")
def list_districts(db: Session = Depends(get_db)) -> dict:
    """Return all 38 Tamil Nadu districts with live article counts."""
    districts = db.query(District).order_by(District.name.asc()).all()
    counts = dict(
        db.query(ArticleLocation.district_id, func.count(ArticleLocation.article_id))
        .join(Article, Article.id == ArticleLocation.article_id)
        .filter(Article.record_origin == "live", ArticleLocation.district_id.isnot(None))
        .group_by(ArticleLocation.district_id)
        .all()
    )
    return {
        "total": len(districts),
        "districts": [
            {
                "id": d.id,
                "canonical_code": d.canonical_code,
                "slug": d.slug,
                "name": d.name,
                "tamil_name": d.tamil_name,
                "region_zone": d.region_zone,
                "headquarters": d.headquarters,
                "latitude": d.latitude,
                "longitude": d.longitude,
                "article_count": counts.get(d.id, 0),
            }
            for d in districts
        ],
    }


@router.get("/districts/{slug}")
def get_district_news(slug: str, category: str | None = None, page: int = 1, db: Session = Depends(get_db)) -> dict:
    """Return district metadata and paginated regional news."""
    dist = db.query(District).filter_by(slug=slug).first()
    if not dist:
        raise HTTPException(status_code=404, detail="District not found.")
    articles = query_articles(db, district_slug=slug, category_slug=category, page=page, per_page=15)
    return {
        "district": {
            "id": dist.id,
            "canonical_code": dist.canonical_code,
            "slug": dist.slug,
            "name": dist.name,
            "tamil_name": dist.tamil_name,
            "region_zone": dist.region_zone,
            "headquarters": dist.headquarters,
            "latitude": dist.latitude,
            "longitude": dist.longitude,
        },
        **articles,
    }


@router.get("/map/markers")
def get_map_markers(
    category: str | None = None,
    district: str | None = None,
    hours: int = 168,
    db: Session = Depends(get_db),
) -> dict:
    """Return strictly grounded geographic markers for Tamil Nadu map (no invented coords)."""
    cutoff = datetime.utcnow() - timedelta(hours=max(1, hours))
    districts = db.query(District).order_by(District.name.asc()).all()

    q = (
        db.query(Article, ArticleLocation, District)
        .join(ArticleLocation, Article.id == ArticleLocation.article_id)
        .join(District, ArticleLocation.district_id == District.id)
        .filter(
            Article.record_origin == "live",
            Article.published_at >= cutoff,
            ArticleLocation.precision_level.in_(["confirmed", "inferred_district"]),
        )
    )
    if category and category != "all":
        q = q.join(ArticleCategory, Article.category_id == ArticleCategory.id).filter(ArticleCategory.slug == category)
    if district and district != "all":
        q = q.filter(District.slug == district)

    rows = q.order_by(Article.published_at.desc()).limit(250).all()

    markers = []
    counts_by_district: dict[str, int] = {}
    developing_by_district: dict[str, int] = {}

    for art, loc, dist in rows:
        lat = loc.city.latitude if loc.city else dist.latitude
        lon = loc.city.longitude if loc.city else dist.longitude
        counts_by_district[dist.slug] = counts_by_district.get(dist.slug, 0) + 1
        if art.event_status in ("breaking", "developing"):
            developing_by_district[dist.slug] = developing_by_district.get(dist.slug, 0) + 1
        markers.append(
            {
                "article_id": art.id,
                "title": art.title,
                "publisher": art.publisher_name,
                "category": art.category.name if art.category else "Latest",
                "category_slug": art.category.slug if art.category else "latest",
                "district": dist.name,
                "district_slug": dist.slug,
                "city": loc.city.name if loc.city else None,
                "precision": loc.precision_level,
                "event_status": art.event_status,
                "published_at": art.published_at.strftime("%b %d, %H:%M"),
                "latitude": lat,
                "longitude": lon,
            }
        )

    # Count unlocated regional TN articles separately
    unlocated_count = (
        db.query(func.count(Article.id))
        .outerjoin(ArticleLocation, Article.id == ArticleLocation.article_id)
        .filter(
            Article.record_origin == "live",
            Article.geo_scope == "tamil_nadu",
            Article.published_at >= cutoff,
            (ArticleLocation.district_id.is_(None)),
        )
        .scalar()
        or 0
    )

    return {
        "markers": markers,
        "district_summary": [
            {
                "slug": d.slug,
                "name": d.name,
                "latitude": d.latitude,
                "longitude": d.longitude,
                "count": counts_by_district.get(d.slug, 0),
                "developing": developing_by_district.get(d.slug, 0),
            }
            for d in districts
        ],
        "unlocated_tn_count": unlocated_count,
    }
