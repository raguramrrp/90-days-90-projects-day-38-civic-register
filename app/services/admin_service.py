"""Administrative operations with persistent audit logging."""

from __future__ import annotations

import re
from datetime import datetime

from sqlalchemy.orm import Session

from app.database.models import (
    Article,
    ArticleCategory,
    ArticleLocation,
    ArticleTopic,
    AuditLog,
    ClusterArticle,
    District,
    IngestionJob,
    Location,
    NewsSource,
    SourcePermission,
    StoryCluster,
    User,
)
from app.ingestion.pipeline import ingest_source
from app.nlp.story_clusters import build_traceable_summary_and_comparison


def record_audit_log(
    db: Session,
    actor: User | None,
    action: str,
    target_type: str,
    target_id: str | int = "",
    details: dict | None = None,
) -> AuditLog:
    """Persist an administrative audit log entry."""
    entry = AuditLog(
        actor_user_id=actor.id if actor else None,
        actor_email=actor.email if actor else "system",
        action=action,
        target_type=target_type,
        target_id=str(target_id),
        details=details or {},
    )
    db.add(entry)
    db.commit()
    return entry


def _slugify(value: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", value.lower()).strip("-")[:110]


def create_or_update_source(db: Session, actor: User, payload: dict, source_id: int | None = None) -> NewsSource:
    """Create or edit a configured news source and record audit trail."""
    if source_id:
        src = db.query(NewsSource).filter_by(id=source_id).first()
        if not src:
            raise ValueError("Source not found.")
        for field in (
            "name", "website", "feed_url", "source_type", "category_hint",
            "geo_scope", "district_hint", "language", "polling_interval_minutes",
            "is_enabled", "is_official",
        ):
            if field in payload and payload[field] is not None:
                setattr(src, field, payload[field])
        db.commit()
        record_audit_log(db, actor, "update_source", "news_source", src.id, {"name": src.name})
        return src

    slug = payload.get("slug") or _slugify(payload["name"])
    src = NewsSource(
        name=payload["name"],
        slug=slug,
        website=payload["website"],
        feed_url=payload["feed_url"],
        source_type=payload.get("source_type", "rss"),
        category_hint=payload.get("category_hint", "latest"),
        geo_scope=payload.get("geo_scope", "india"),
        district_hint=payload.get("district_hint") or None,
        language=payload.get("language", "en"),
        polling_interval_minutes=int(payload.get("polling_interval_minutes", 15)),
        is_enabled=bool(payload.get("is_enabled", True)),
        is_official=bool(payload.get("is_official", False)),
    )
    db.add(src)
    db.flush()
    db.add(
        SourcePermission(
            source_id=src.id,
            license_notes=payload.get("license_notes", "Configured by administrator."),
        )
    )
    db.commit()
    record_audit_log(db, actor, "create_source", "news_source", src.id, {"name": src.name, "feed_url": src.feed_url})
    return src


def retry_ingestion_job(db: Session, actor: User, job_id: int) -> dict:
    """Retry a failed or completed ingestion job for its source."""
    job = db.query(IngestionJob).filter_by(id=job_id).first()
    if not job:
        raise ValueError("Ingestion job not found.")
    source = db.query(NewsSource).filter_by(id=job.source_id).first()
    if not source:
        raise ValueError("Associated source not found.")
    result = ingest_source(db, source, trigger_type="retry")
    record_audit_log(db, actor, "retry_ingestion", "ingestion_job", job_id, result)
    return result


def correct_article_metadata(
    db: Session,
    actor: User,
    article_id: int,
    category_slug: str | None = None,
    district_slug: str | None = None,
) -> Article:
    """Allow an administrator/editor to correct an article's category or district tag."""
    article = db.query(Article).filter_by(id=article_id).first()
    if not article:
        raise ValueError("Article not found.")

    changes: dict = {}
    if category_slug:
        cat = db.query(ArticleCategory).filter_by(slug=category_slug).first()
        if cat:
            article.category_id = cat.id
            changes["category"] = category_slug

    if district_slug is not None:
        db.query(ArticleLocation).filter_by(article_id=article.id).delete()
        if district_slug:
            dist = db.query(District).filter_by(slug=district_slug).first()
            loc = db.query(Location).filter_by(slug=f"district-{district_slug}").first()
            if dist and loc:
                db.add(
                    ArticleLocation(
                        article_id=article.id,
                        location_id=loc.id,
                        district_id=dist.id,
                        precision_level="confirmed",
                        confidence=1.0,
                        matched_term=f"editor:{dist.name}",
                        is_primary=True,
                    )
                )
                article.geo_scope = "tamil_nadu"
                changes["district"] = district_slug
        else:
            changes["district"] = "cleared"

    db.commit()
    record_audit_log(db, actor, "correct_article_metadata", "article", article_id, changes)
    return article


def merge_story_clusters(db: Session, actor: User, source_cluster_id: int, target_cluster_id: int) -> StoryCluster:
    """Merge source_cluster into target_cluster and recompute cluster metadata."""
    if source_cluster_id == target_cluster_id:
        raise ValueError("Cannot merge a cluster with itself.")
    src_cl = db.query(StoryCluster).filter_by(id=source_cluster_id).first()
    tgt_cl = db.query(StoryCluster).filter_by(id=target_cluster_id).first()
    if not src_cl or not tgt_cl:
        raise ValueError("Cluster not found.")

    db.query(ClusterArticle).filter_by(cluster_id=src_cl.id).update({"cluster_id": tgt_cl.id})
    db.flush()

    members = (
        db.query(Article)
        .join(ClusterArticle, ClusterArticle.article_id == Article.id)
        .filter(ClusterArticle.cluster_id == tgt_cl.id)
        .order_by(Article.published_at.asc())
        .all()
    )
    if members:
        comp = build_traceable_summary_and_comparison(
            [
                {
                    "id": m.id,
                    "title": m.title,
                    "excerpt": m.summary_excerpt,
                    "publisher_name": m.publisher_name,
                    "canonical_url": m.canonical_url,
                    "published_at": m.published_at,
                    "is_official_source": m.is_official_source,
                    "is_breaking_candidate": m.is_breaking_candidate,
                }
                for m in members
            ]
        )
        tgt_cl.summary = comp["summary_text"]
        tgt_cl.verification_status = comp["verification_status"]
        tgt_cl.source_count = len({m.publisher_name for m in members})
        tgt_cl.article_count = len(members)
        tgt_cl.first_reported_at = members[0].published_at
        tgt_cl.last_updated_at = members[-1].published_at
        tgt_cl.needs_review = False

    db.delete(src_cl)
    db.commit()
    record_audit_log(
        db,
        actor,
        "merge_clusters",
        "story_cluster",
        target_cluster_id,
        {"merged_from": source_cluster_id, "article_count": tgt_cl.article_count},
    )
    return tgt_cl


def split_article_from_cluster(db: Session, actor: User, cluster_id: int, article_id: int) -> StoryCluster:
    """Detach an article into its own standalone story cluster."""
    ca = db.query(ClusterArticle).filter_by(cluster_id=cluster_id, article_id=article_id).first()
    if not ca:
        raise ValueError("Article is not in the specified cluster.")
    article = db.query(Article).filter_by(id=article_id).first()
    if not article:
        raise ValueError("Article not found.")

    new_cluster = StoryCluster(
        cluster_key=f"split-{article.id}-{int(datetime.utcnow().timestamp())}",
        headline=article.title,
        summary=article.summary_excerpt,
        primary_category=article.category.slug if article.category else "latest",
        geo_scope=article.geo_scope,
        event_status=article.event_status,
        verification_status="Single-source report",
        source_count=1,
        article_count=1,
        needs_review=False,
        first_reported_at=article.published_at,
        last_updated_at=article.published_at,
    )
    db.add(new_cluster)
    db.flush()
    ca.cluster_id = new_cluster.id
    ca.similarity_score = 1.0

    orig = db.query(StoryCluster).filter_by(id=cluster_id).first()
    if orig:
        rem = (
            db.query(Article)
            .join(ClusterArticle, ClusterArticle.article_id == Article.id)
            .filter(ClusterArticle.cluster_id == orig.id)
            .all()
        )
        orig.article_count = len(rem)
        orig.source_count = len({r.publisher_name for r in rem})

    db.commit()
    record_audit_log(db, actor, "split_cluster", "story_cluster", cluster_id, {"article_id": article_id, "new_cluster": new_cluster.id})
    return new_cluster


def resolve_topic_review(db: Session, actor: User, article_id: int, topic_id: int, approve: bool = True) -> None:
    """Approve or remove an uncertain topic assignment."""
    from app.database.models import ArticleTopic

    row = db.query(ArticleTopic).filter_by(article_id=article_id, topic_id=topic_id).first()
    if not row:
        raise ValueError("Topic assignment not found.")
    if approve:
        row.needs_review = False
    else:
        db.delete(row)
    db.commit()
    record_audit_log(
        db,
        actor,
        "review_topic_assignment",
        "article_topic",
        f"{article_id}:{topic_id}",
        {"approved": approve},
    )
