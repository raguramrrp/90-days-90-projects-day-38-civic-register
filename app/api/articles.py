"""Article browsing, search autocomplete, detail, and saved article endpoints."""

from __future__ import annotations

from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.database.models import (
    Article,
    ArticleEntity,
    ArticleLocation,
    ArticleSummary,
    ClusterArticle,
    NamedEntity,
    SavedArticle,
    User,
)
from app.database.session import get_db
from app.services.auth_service import get_current_user, require_user
from app.services.news_service import query_articles, serialize_article_card

router = APIRouter(prefix="/api/articles", tags=["articles"])


class SaveArticleRequest(BaseModel):
    note: str = ""


@router.get("")
def list_articles(
    category: str | None = None,
    geo_scope: str | None = None,
    district: str | None = None,
    source: str | None = None,
    lang: str | None = None,
    q: str | None = None,
    date_from: str | None = None,
    date_to: str | None = None,
    sort: str = "latest",
    origin: str = "live",
    page: int = Query(default=1, ge=1),
    per_page: int = Query(default=18, ge=1, le=60),
    db: Session = Depends(get_db),
) -> dict:
    """Search and filter ingested articles with pagination."""
    dt_from = datetime.fromisoformat(date_from) if date_from else None
    dt_to = datetime.fromisoformat(date_to) if date_to else None
    return query_articles(
        db,
        category_slug=category,
        geo_scope=geo_scope,
        district_slug=district,
        source_slug=source,
        language_code=lang,
        search_q=q,
        date_from=dt_from,
        date_to=dt_to,
        sort_by=sort,
        origin=origin,
        ui_lang=lang if lang in ("en", "ta") else "en",
        page=page,
        per_page=per_page,
    )


@router.get("/search-suggest")
def search_suggestions(q: str = Query(min_length=2), db: Session = Depends(get_db)) -> dict:
    """Return quick headline and district autocomplete matches."""
    from app.database.models import District

    pattern = f"%{q.strip()}%"
    articles = (
        db.query(Article)
        .filter(Article.record_origin == "live", Article.title.ilike(pattern))
        .order_by(Article.published_at.desc())
        .limit(6)
        .all()
    )
    districts = (
        db.query(District)
        .filter(District.name.ilike(pattern))
        .order_by(District.name.asc())
        .limit(5)
        .all()
    )
    return {
        "articles": [
            {"id": a.id, "title": a.title, "publisher": a.publisher_name}
            for a in articles
        ],
        "districts": [{"slug": d.slug, "name": d.name} for d in districts],
    }


@router.get("/{article_id}")
def get_article_detail(article_id: int, db: Session = Depends(get_db), user: User | None = Depends(get_current_user)) -> dict:
    """Return full article intelligence payload."""
    art = db.query(Article).filter(Article.id == article_id).first()
    if not art:
        raise HTTPException(status_code=404, detail="Article not found.")
    card = serialize_article_card(art)
    entities = (
        db.query(NamedEntity.name, NamedEntity.entity_type, ArticleEntity.mentions)
        .join(ArticleEntity, ArticleEntity.entity_id == NamedEntity.id)
        .filter(ArticleEntity.article_id == art.id)
        .all()
    )
    ca = db.query(ClusterArticle).filter_by(article_id=art.id).first()
    summary_obj = db.query(ArticleSummary).filter_by(cluster_id=ca.cluster_id).first() if ca else None
    is_saved = bool(user and db.query(SavedArticle).filter_by(user_id=user.id, article_id=art.id).first())
    return {
        **card,
        "raw_text": art.content.cleaned_text if art.content else art.summary_excerpt,
        "keywords": [{"keyword": k.keyword, "score": k.tfidf_score} for k in art.keywords],
        "entities": [{"name": n, "type": t, "mentions": m} for n, t, m in entities],
        "cluster_id": ca.cluster_id if ca else None,
        "ai_summary": summary_obj.summary_text if summary_obj else None,
        "ai_citations": summary_obj.source_citations if summary_obj else [],
        "is_saved": is_saved,
    }


@router.post("/{article_id}/save")
def toggle_save_article(
    article_id: int,
    payload: SaveArticleRequest | None = None,
    db: Session = Depends(get_db),
    user: User = Depends(require_user),
) -> dict:
    """Bookmark or unbookmark an article for the signed-in user."""
    art = db.query(Article).filter_by(id=article_id).first()
    if not art:
        raise HTTPException(status_code=404, detail="Article not found.")
    existing = db.query(SavedArticle).filter_by(user_id=user.id, article_id=article_id).first()
    if existing:
        db.delete(existing)
        db.commit()
        return {"saved": False, "article_id": article_id}
    db.add(SavedArticle(user_id=user.id, article_id=article_id, note=(payload.note if payload else "")))
    db.commit()
    return {"saved": True, "article_id": article_id}
