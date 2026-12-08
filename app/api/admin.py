"""Protected administration API endpoints for sources, jobs, clusters, and audit logs."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.database.models import AuditLog, IngestionJob, NewsSource, User
from app.database.session import get_db
from app.ingestion.pipeline import ingest_source
from app.services.admin_service import (
    correct_article_metadata,
    create_or_update_source,
    merge_story_clusters,
    record_audit_log,
    resolve_topic_review,
    retry_ingestion_job,
    split_article_from_cluster,
)
from app.services.auth_service import require_admin

router = APIRouter(prefix="/api/admin", tags=["admin"])


class SourcePayload(BaseModel):
    name: str
    website: str
    feed_url: str
    source_type: str = "rss"
    category_hint: str = "latest"
    geo_scope: str = "india"
    district_hint: str | None = None
    language: str = "en"
    polling_interval_minutes: int = 15
    is_enabled: bool = True
    is_official: bool = False
    license_notes: str = "Configured by administrator."


class ArticleCorrectionPayload(BaseModel):
    category_slug: str | None = None
    district_slug: str | None = None


class MergeClusterPayload(BaseModel):
    source_cluster_id: int
    target_cluster_id: int


class SplitClusterPayload(BaseModel):
    article_id: int


@router.get("/sources")
def admin_list_sources(db: Session = Depends(get_db), _admin: User = Depends(require_admin)) -> dict:
    sources = db.query(NewsSource).order_by(NewsSource.name.asc()).all()
    return {
        "sources": [
            {
                "id": s.id,
                "name": s.name,
                "slug": s.slug,
                "website": s.website,
                "feed_url": s.feed_url,
                "source_type": s.source_type,
                "category_hint": s.category_hint,
                "geo_scope": s.geo_scope,
                "district_hint": s.district_hint,
                "language": s.language,
                "polling_interval_minutes": s.polling_interval_minutes,
                "is_enabled": s.is_enabled,
                "is_official": s.is_official,
                "requires_credential": s.requires_credential,
                "last_successful_fetch": s.last_successful_fetch.isoformat() if s.last_successful_fetch else None,
                "last_error": s.last_error,
            }
            for s in sources
        ]
    }


@router.post("/sources")
def admin_create_source(
    payload: SourcePayload,
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
) -> dict:
    src = create_or_update_source(db, admin, payload.model_dump())
    return {"status": "ok", "id": src.id, "slug": src.slug}


@router.put("/sources/{source_id}")
def admin_update_source(
    source_id: int,
    payload: SourcePayload,
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
) -> dict:
    try:
        src = create_or_update_source(db, admin, payload.model_dump(), source_id=source_id)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return {"status": "ok", "id": src.id}


@router.post("/sources/{source_id}/toggle")
def admin_toggle_source(source_id: int, db: Session = Depends(get_db), admin: User = Depends(require_admin)) -> dict:
    src = db.query(NewsSource).filter_by(id=source_id).first()
    if not src:
        raise HTTPException(status_code=404, detail="Source not found.")
    src.is_enabled = not src.is_enabled
    db.commit()
    record_audit_log(db, admin, "toggle_source", "news_source", src.id, {"is_enabled": src.is_enabled})
    return {"status": "ok", "is_enabled": src.is_enabled}


@router.post("/sources/{source_id}/ingest")
def admin_ingest_source(source_id: int, db: Session = Depends(get_db), admin: User = Depends(require_admin)) -> dict:
    src = db.query(NewsSource).filter_by(id=source_id).first()
    if not src:
        raise HTTPException(status_code=404, detail="Source not found.")
    result = ingest_source(db, src, trigger_type="manual")
    record_audit_log(db, admin, "manual_ingest", "news_source", src.id, result)
    return result


@router.get("/jobs")
def admin_list_jobs(db: Session = Depends(get_db), _admin: User = Depends(require_admin)) -> dict:
    jobs = db.query(IngestionJob).order_by(IngestionJob.started_at.desc()).limit(50).all()
    return {
        "jobs": [
            {
                "id": j.id,
                "source_id": j.source_id,
                "source_name": j.source.name if j.source else str(j.source_id),
                "status": j.status,
                "trigger_type": j.trigger_type,
                "items_fetched": j.items_fetched,
                "items_inserted": j.items_inserted,
                "duplicates_skipped": j.duplicates_skipped,
                "error_message": j.error_message,
                "started_at": j.started_at.strftime("%Y-%m-%d %H:%M:%S"),
            }
            for j in jobs
        ]
    }


@router.post("/jobs/{job_id}/retry")
def admin_retry_job(job_id: int, db: Session = Depends(get_db), admin: User = Depends(require_admin)) -> dict:
    try:
        return retry_ingestion_job(db, admin, job_id)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.post("/articles/{article_id}/correct")
def admin_correct_article(
    article_id: int,
    payload: ArticleCorrectionPayload,
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
) -> dict:
    try:
        art = correct_article_metadata(
            db, admin, article_id, category_slug=payload.category_slug, district_slug=payload.district_slug
        )
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return {"status": "ok", "article_id": art.id}


@router.post("/clusters/merge")
def admin_merge_clusters(
    payload: MergeClusterPayload,
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
) -> dict:
    try:
        merged = merge_story_clusters(db, admin, payload.source_cluster_id, payload.target_cluster_id)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return {"status": "ok", "cluster_id": merged.id, "article_count": merged.article_count}


@router.post("/clusters/{cluster_id}/split")
def admin_split_cluster(
    cluster_id: int,
    payload: SplitClusterPayload,
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
) -> dict:
    try:
        new_cl = split_article_from_cluster(db, admin, cluster_id, payload.article_id)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return {"status": "ok", "new_cluster_id": new_cl.id}


@router.post("/topics/{article_id}/{topic_id}/review")
def admin_review_topic(
    article_id: int,
    topic_id: int,
    approve: bool = True,
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
) -> dict:
    try:
        resolve_topic_review(db, admin, article_id, topic_id, approve=approve)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return {"status": "ok"}


@router.get("/audit-logs")
def admin_audit_logs(db: Session = Depends(get_db), _admin: User = Depends(require_admin)) -> dict:
    logs = db.query(AuditLog).order_by(AuditLog.created_at.desc()).limit(60).all()
    return {
        "logs": [
            {
                "id": l.id,
                "actor": l.actor_email,
                "action": l.action,
                "target": f"{l.target_type}:{l.target_id}",
                "details": l.details,
                "created_at": l.created_at.strftime("%Y-%m-%d %H:%M:%S"),
            }
            for l in logs
        ]
    }
