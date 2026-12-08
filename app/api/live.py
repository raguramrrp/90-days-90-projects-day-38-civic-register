"""Live news monitoring API and Server-Sent Events (SSE) stream."""

from __future__ import annotations

import asyncio
import json
from datetime import datetime

from fastapi import APIRouter, Depends, Request
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from app.database.models import Article, NewsSource, StoryCluster, TrendSnapshot
from app.database.session import get_db
from app.ingestion.pipeline import ingest_all_enabled_sources, live_broker
from app.services.news_service import serialize_article_card

router = APIRouter(prefix="/api/live", tags=["live"])


@router.get("/feed")
def get_live_snapshot(db: Session = Depends(get_db)) -> dict:
    """Return latest ingested articles, source health, developing stories, and recent topics."""
    articles = (
        db.query(Article)
        .filter(Article.record_origin == "live")
        .order_by(Article.ingested_at.desc(), Article.published_at.desc())
        .limit(25)
        .all()
    )
    sources = db.query(NewsSource).order_by(NewsSource.is_enabled.desc(), NewsSource.name.asc()).all()
    developing = (
        db.query(StoryCluster)
        .filter(StoryCluster.event_status.in_(["breaking", "developing", "updated"]))
        .order_by(StoryCluster.last_updated_at.desc())
        .limit(10)
        .all()
    )
    topics = (
        db.query(TrendSnapshot)
        .filter(TrendSnapshot.window_label == "1h", TrendSnapshot.geo_filter == "all")
        .order_by(TrendSnapshot.article_count.desc())
        .limit(10)
        .all()
    )

    return {
        "server_time": datetime.utcnow().isoformat(),
        "articles": [
            {
                **serialize_article_card(a),
                "ingested_at_str": a.ingested_at.strftime("%Y-%m-%d %H:%M UTC"),
                "published_at_str": a.published_at.strftime("%Y-%m-%d %H:%M UTC"),
                "verified_at_str": a.last_verified_at.strftime("%Y-%m-%d %H:%M UTC"),
            }
            for a in articles
        ],
        "sources": [
            {
                "id": s.id,
                "name": s.name,
                "is_enabled": s.is_enabled,
                "requires_credential": s.requires_credential,
                "last_successful_fetch": s.last_successful_fetch.strftime("%Y-%m-%d %H:%M UTC") if s.last_successful_fetch else None,
                "last_error": s.last_error,
            }
            for s in sources
        ],
        "developing": [
            {
                "id": c.id,
                "headline": c.headline,
                "event_status": c.event_status,
                "source_count": c.source_count,
                "last_updated_at": c.last_updated_at.strftime("%Y-%m-%d %H:%M UTC"),
            }
            for c in developing
        ],
        "emerging_topics": [
            {"term": t.topic_term, "count": t.article_count, "growth": t.growth_rate}
            for t in topics
        ],
    }


@router.post("/refresh")
def trigger_live_refresh(db: Session = Depends(get_db)) -> dict:
    """Trigger an immediate ingestion check on enabled sources."""
    results = ingest_all_enabled_sources(db, trigger_type="manual")
    inserted_total = sum(r.get("inserted", 0) for r in results)
    return {"status": "ok", "sources_checked": len(results), "inserted_total": inserted_total, "results": results}


@router.get("/stream")
async def stream_live_events(request: Request) -> StreamingResponse:
    """Server-Sent Events stream notifying clients of real ingestion updates."""
    queue = live_broker.subscribe()

    async def event_generator():
        try:
            yield f"event: connected\ndata: {json.dumps({'status': 'connected', 'ts': datetime.utcnow().isoformat()})}\n\n"
            while True:
                if await request.is_disconnected():
                    break
                try:
                    msg = await asyncio.wait_for(queue.get(), timeout=15.0)
                    yield f"event: {msg['event']}\ndata: {json.dumps(msg)}\n\n"
                except asyncio.TimeoutError:
                    yield f"event: heartbeat\ndata: {json.dumps({'ts': datetime.utcnow().isoformat()})}\n\n"
        finally:
            live_broker.unsubscribe(queue)

    return StreamingResponse(event_generator(), media_type="text/event-stream")
