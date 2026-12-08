"""Topic intelligence, emerging trends, story clusters, and breaking-event API endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.database.models import (
    Article,
    ArticleCategory,
    ArticleLanguage,
    ArticleLocation,
    ArticleSummary,
    ArticleTopic,
    ClusterArticle,
    District,
    NewsSource,
    SourceComparison,
    StoryCluster,
    Topic,
    TrendSnapshot,
)
from app.database.session import get_db
from app.services.news_service import serialize_article_card

router = APIRouter(prefix="/api/intelligence", tags=["intelligence"])


@router.get("/topics")
def list_topics(db: Session = Depends(get_db)) -> dict:
    """List NMF-discovered topics with associated article counts."""
    topics = db.query(Topic).order_by(Topic.updated_at.desc()).all()
    counts = dict(
        db.query(ArticleTopic.topic_id, func.count(ArticleTopic.article_id))
        .group_by(ArticleTopic.topic_id)
        .all()
    )
    return {
        "topics": [
            {
                "id": t.id,
                "slug": t.slug,
                "name": t.name,
                "top_terms": t.top_terms,
                "model_name": t.model_name,
                "article_count": counts.get(t.id, 0),
            }
            for t in topics
        ]
    }


@router.get("/trends")
def get_trends(window: str = "24h", geo: str = "all", db: Session = Depends(get_db)) -> dict:
    """Return real time-window emerging trends."""
    rows = (
        db.query(TrendSnapshot)
        .filter(TrendSnapshot.window_label == window, TrendSnapshot.geo_filter == geo)
        .order_by(TrendSnapshot.is_emerging.desc(), TrendSnapshot.growth_rate.desc(), TrendSnapshot.article_count.desc())
        .all()
    )
    return {
        "window": window,
        "geo": geo,
        "trends": [
            {
                "topic_term": r.topic_term,
                "article_count": r.article_count,
                "previous_count": r.previous_count,
                "growth_rate": r.growth_rate,
                "geographic_spread": r.geographic_spread,
                "publisher_count": r.publisher_count,
                "is_emerging": r.is_emerging,
                "methodology_note": r.methodology_note,
            }
            for r in rows
        ],
    }


@router.get("/clusters")
def list_clusters(status: str | None = None, db: Session = Depends(get_db)) -> dict:
    """List story clusters ordered by latest update."""
    q = db.query(StoryCluster)
    if status:
        q = q.filter(StoryCluster.event_status == status)
    clusters = q.order_by(StoryCluster.source_count.desc(), StoryCluster.last_updated_at.desc()).limit(50).all()
    return {
        "clusters": [
            {
                "id": c.id,
                "headline": c.headline,
                "summary": c.summary,
                "primary_category": c.primary_category,
                "geo_scope": c.geo_scope,
                "event_status": c.event_status,
                "verification_status": c.verification_status,
                "source_count": c.source_count,
                "article_count": c.article_count,
                "first_reported_at": c.first_reported_at.isoformat(),
                "last_updated_at": c.last_updated_at.isoformat(),
            }
            for c in clusters
        ]
    }


@router.get("/clusters/{cluster_id}")
def get_cluster_detail(cluster_id: int, db: Session = Depends(get_db)) -> dict:
    """Return full story cluster timeline, source comparison, and traceable citations."""
    cluster = db.query(StoryCluster).filter_by(id=cluster_id).first()
    if not cluster:
        raise HTTPException(status_code=404, detail="Story cluster not found.")
    members = (
        db.query(Article, ClusterArticle.similarity_score)
        .join(ClusterArticle, ClusterArticle.article_id == Article.id)
        .filter(ClusterArticle.cluster_id == cluster.id)
        .order_by(Article.published_at.asc())
        .all()
    )
    comp = db.query(SourceComparison).filter_by(cluster_id=cluster.id).first()
    summary_obj = db.query(ArticleSummary).filter_by(cluster_id=cluster.id).first()
    return {
        "id": cluster.id,
        "headline": cluster.headline,
        "summary": cluster.summary,
        "event_status": cluster.event_status,
        "verification_status": cluster.verification_status,
        "source_count": cluster.source_count,
        "article_count": cluster.article_count,
        "first_reported_at": cluster.first_reported_at.isoformat(),
        "last_updated_at": cluster.last_updated_at.isoformat(),
        "common_facts": comp.common_facts if comp else [],
        "differing_details": comp.differing_details if comp else [],
        "evidence_rule": comp.evidence_rule if comp else "",
        "citations": summary_obj.source_citations if summary_obj else [],
        "timeline": [
            {**serialize_article_card(art), "similarity_score": sim}
            for art, sim in members
        ],
    }


@router.get("/breaking")
def get_breaking_events(db: Session = Depends(get_db)) -> dict:
    """Return evidence-backed breaking and developing clusters and articles."""
    clusters = (
        db.query(StoryCluster)
        .filter(StoryCluster.event_status.in_(["breaking", "developing", "updated"]))
        .order_by(StoryCluster.last_updated_at.desc())
        .limit(30)
        .all()
    )
    articles = (
        db.query(Article)
        .filter(
            Article.record_origin == "live",
            Article.event_status.in_(["breaking", "developing"]),
        )
        .order_by(Article.published_at.desc())
        .limit(30)
        .all()
    )
    return {
        "clusters": [
            {
                "id": c.id,
                "headline": c.headline,
                "event_status": c.event_status,
                "verification_status": c.verification_status,
                "source_count": c.source_count,
                "article_count": c.article_count,
                "first_reported_at": c.first_reported_at.isoformat(),
                "last_updated_at": c.last_updated_at.isoformat(),
            }
            for c in clusters
        ],
        "articles": [serialize_article_card(a) for a in articles],
    }


@router.get("/overview")
def get_analytics_overview(db: Session = Depends(get_db)) -> dict:
    """Return database-backed intelligence metrics for Plotly visualizations."""
    cat_rows = (
        db.query(ArticleCategory.name, func.count(Article.id))
        .join(Article, Article.category_id == ArticleCategory.id)
        .filter(Article.record_origin == "live")
        .group_by(ArticleCategory.name)
        .order_by(func.count(Article.id).desc())
        .all()
    )
    lang_rows = (
        db.query(ArticleLanguage.name, func.count(Article.id))
        .join(Article, Article.language_id == ArticleLanguage.id)
        .filter(Article.record_origin == "live")
        .group_by(ArticleLanguage.name)
        .all()
    )
    scope_rows = (
        db.query(Article.geo_scope, func.count(Article.id))
        .filter(Article.record_origin == "live")
        .group_by(Article.geo_scope)
        .all()
    )
    dist_rows = (
        db.query(District.name, func.count(ArticleLocation.article_id))
        .join(ArticleLocation, ArticleLocation.district_id == District.id)
        .join(Article, Article.id == ArticleLocation.article_id)
        .filter(Article.record_origin == "live")
        .group_by(District.name)
        .order_by(func.count(ArticleLocation.article_id).desc())
        .limit(12)
        .all()
    )
    source_rows = (
        db.query(NewsSource.name, func.count(Article.id))
        .join(Article, Article.source_id == NewsSource.id)
        .filter(Article.record_origin == "live")
        .group_by(NewsSource.name)
        .order_by(func.count(Article.id).desc())
        .limit(10)
        .all()
    )

    return {
        "by_category": [{"label": k, "count": v} for k, v in cat_rows],
        "by_language": [{"label": k, "count": v} for k, v in lang_rows],
        "by_scope": [{"label": k, "count": v} for k, v in scope_rows],
        "top_districts": [{"label": k, "count": v} for k, v in dist_rows],
        "by_source": [{"label": k, "count": v} for k, v in source_rows],
        "total_articles": db.query(func.count(Article.id)).filter(Article.record_origin == "live").scalar() or 0,
        "total_clusters": db.query(func.count(StoryCluster.id)).scalar() or 0,
    }
