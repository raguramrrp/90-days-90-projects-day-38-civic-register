"""End-to-end article ingestion, incremental NLP processing, and SSE event broadcasting."""

from __future__ import annotations

import asyncio
from datetime import datetime
from typing import Any

from sqlalchemy.orm import Session

from app.database.models import (
    Article,
    ArticleCategory,
    ArticleContent,
    ArticleEntity,
    ArticleLanguage,
    ArticleLocation,
    ArticleSummary,
    ArticleTopic,
    City,
    ClusterArticle,
    District,
    ExtractedKeyword,
    IngestionJob,
    IngestionLog,
    NamedEntity,
    NewsSource,
    SentimentResult,
    SourceComparison,
    StoryCluster,
    Topic,
    TrendSnapshot,
)
from app.ingestion.classifier import classify_article_category
from app.ingestion.deduplicator import canonicalize_url, compute_title_hash, is_duplicate_article
from app.ingestion.location_tagger import resolve_article_locations
from app.ingestion.rss_fetcher import FetchedFeedItem, fetch_rss_source, parse_feed_xml
from app.nlp.entities import extract_entities
from app.nlp.keywords import extract_keywords_for_corpus
from app.nlp.preprocessor import clean_html, detect_language, normalize_for_nlp
from app.nlp.sentiment import analyze_sentiment
from app.nlp.story_clusters import determine_event_status, group_articles_into_story_clusters
from app.nlp.topic_model import NMFTopicModeler
from app.nlp.trends import TIME_WINDOWS, compute_emerging_trends
from app.services.alert_service import dispatch_alerts_for_articles


class LiveEventBroker:
    """In-memory pub/sub broker for Server-Sent Events on the Live Monitor page."""

    def __init__(self) -> None:
        self._subscribers: set[asyncio.Queue[dict[str, Any]]] = set()

    def subscribe(self) -> asyncio.Queue[dict[str, Any]]:
        queue: asyncio.Queue[dict[str, Any]] = asyncio.Queue(maxsize=100)
        self._subscribers.add(queue)
        return queue

    def unsubscribe(self, queue: asyncio.Queue[dict[str, Any]]) -> None:
        self._subscribers.discard(queue)

    def publish(self, event_type: str, payload: dict[str, Any]) -> None:
        dead: list[asyncio.Queue[dict[str, Any]]] = []
        for q in self._subscribers:
            try:
                q.put_nowait({"event": event_type, "data": payload, "ts": datetime.utcnow().isoformat()})
            except asyncio.QueueFull:
                dead.append(q)
        for q in dead:
            self._subscribers.discard(q)


live_broker = LiveEventBroker()


def _store_fetched_items(
    db: Session,
    source: NewsSource,
    items: list[FetchedFeedItem],
    job: IngestionJob,
    record_origin: str | None = None,
) -> list[int]:
    """Deduplicate, classify, geocode, and store newly ingested feed items."""
    categories_by_slug = {c.slug: c for c in db.query(ArticleCategory).all()}
    langs_by_code = {l.code: l for l in db.query(ArticleLanguage).all()}

    inserted_ids: list[int] = []
    now = datetime.utcnow()
    origin = record_origin or source.source_mode or "live"

    for item in items:
        canon_url = canonicalize_url(item.url)
        if not canon_url:
            continue
        norm_title, title_hash = compute_title_hash(item.title)

        if is_duplicate_article(db, canon_url, title_hash, norm_title, item.published_at):
            job.duplicates_skipped += 1
            continue

        combined_text = clean_html(f"{item.title}. {item.raw_text}")
        lang_code, _ = detect_language(combined_text)
        lang_obj = langs_by_code.get(lang_code)
        if not lang_obj:
            lang_obj = ArticleLanguage(code=lang_code, name=lang_code.upper())
            db.add(lang_obj)
            db.flush()
            langs_by_code[lang_code] = lang_obj

        loc_info = resolve_article_locations(
            db,
            title=item.title,
            text=item.raw_text or item.excerpt,
            source_geo_scope=source.geo_scope,
            source_district_hint=source.district_hint,
        )
        geo_scope = loc_info["geo_scope"]

        cat_slug = classify_article_category(
            item.title,
            item.raw_text or item.excerpt,
            source_category_hint=source.category_hint,
            geo_scope=geo_scope,
        )
        cat_obj = categories_by_slug.get(cat_slug) or categories_by_slug.get("latest")

        ev_status, is_breaking = determine_event_status(
            item.title,
            item.raw_text or item.excerpt,
            source_count=1,
            is_official=source.is_official,
            published_at=item.published_at,
            now=now,
        )

        article = Article(
            source_id=source.id,
            category_id=cat_obj.id if cat_obj else None,
            language_id=lang_obj.id,
            canonical_url=canon_url,
            title=item.title[:500],
            normalized_title=norm_title[:500],
            title_hash=title_hash,
            summary_excerpt=(item.excerpt or item.title)[:1000],
            publisher_name=item.publisher_name[:160],
            author=item.author[:160] if item.author else None,
            image_url=item.image_url[:1000] if item.image_url else None,
            geo_scope=geo_scope,
            event_status=ev_status,
            is_breaking_candidate=is_breaking,
            is_official_source=source.is_official,
            record_origin=origin,
            published_at=item.published_at,
            ingested_at=now,
            last_verified_at=now,
        )
        db.add(article)
        db.flush()

        cleaned_body = clean_html(item.raw_text or item.excerpt)
        db.add(
            ArticleContent(
                article_id=article.id,
                raw_text=item.raw_text or item.excerpt,
                cleaned_text=cleaned_body,
                word_count=len(cleaned_body.split()),
                nlp_processed=False,
            )
        )

        if loc_info["location_id"] is not None:
            db.add(
                ArticleLocation(
                    article_id=article.id,
                    location_id=loc_info["location_id"],
                    district_id=loc_info["district_id"],
                    city_id=loc_info["city_id"],
                    precision_level=loc_info["precision_level"],
                    confidence=loc_info["confidence"],
                    matched_term=loc_info["matched_term"],
                    is_primary=True,
                )
            )

        inserted_ids.append(article.id)
        job.items_inserted += 1

    db.commit()
    return inserted_ids


def process_nlp_incremental(db: Session, article_ids: list[int] | None = None, origin_filter: str | None = None) -> dict:
    """Run incremental NLP extraction, story clustering, topic modeling, and trends."""
    query = db.query(Article).join(ArticleContent).filter(ArticleContent.nlp_processed.is_(False))
    if article_ids:
        query = query.filter(Article.id.in_(article_ids))
    if origin_filter:
        query = query.filter(Article.record_origin == origin_filter)

    pending_articles = query.order_by(Article.published_at.desc()).limit(250).all()
    if not pending_articles:
        return {"processed": 0, "clusters_updated": 0}

    district_names = [d.name for d in db.query(District).all()]
    city_names = [c.name for c in db.query(City).all()]

    docs = [f"{a.title}. {a.content.cleaned_text if a.content else a.summary_excerpt}" for a in pending_articles]
    langs = [a.language.code if a.language else "en" for a in pending_articles]
    kw_batches = extract_keywords_for_corpus(docs, languages=langs, top_k=8)

    now = datetime.utcnow()
    for art, doc_text, lang_code, kws in zip(pending_articles, docs, langs, kw_batches):
        # Keywords
        db.query(ExtractedKeyword).filter_by(article_id=art.id).delete()
        for kw in kws:
            db.add(
                ExtractedKeyword(
                    article_id=art.id,
                    keyword=kw["keyword"][:120],
                    tfidf_score=kw["tfidf_score"],
                    frequency=kw["frequency"],
                )
            )

        # Sentiment
        sent = analyze_sentiment(doc_text, language=lang_code)
        existing_sent = db.query(SentimentResult).filter_by(article_id=art.id).first()
        if existing_sent:
            existing_sent.label = sent["label"]
            existing_sent.confidence = sent["confidence"]
            existing_sent.polarity_score = sent["polarity_score"]
            existing_sent.computed_at = now
        else:
            db.add(
                SentimentResult(
                    article_id=art.id,
                    label=sent["label"],
                    confidence=sent["confidence"],
                    polarity_score=sent["polarity_score"],
                )
            )

        # Named entities
        entities = extract_entities(doc_text, district_names=district_names, city_names=city_names)
        for ent in entities:
            ne = (
                db.query(NamedEntity)
                .filter_by(normalized_name=ent["normalized_name"], entity_type=ent["entity_type"])
                .first()
            )
            if not ne:
                ne = NamedEntity(
                    name=ent["name"][:200],
                    normalized_name=ent["normalized_name"][:200],
                    entity_type=ent["entity_type"],
                )
                db.add(ne)
                db.flush()
            if not db.query(ArticleEntity).filter_by(article_id=art.id, entity_id=ne.id).first():
                db.add(ArticleEntity(article_id=art.id, entity_id=ne.id, mentions=ent["mentions"]))

        if art.content:
            art.content.nlp_processed = True
            art.content.processed_at = now

    db.commit()

    # Run NMF topic discovery & Story Clustering on recent 200 articles of matching origin
    scope_origin = origin_filter or pending_articles[0].record_origin
    recent_articles = (
        db.query(Article)
        .filter(Article.record_origin == scope_origin)
        .order_by(Article.published_at.desc())
        .limit(200)
        .all()
    )

    if len(recent_articles) >= 2:
        topic_docs = [f"{a.title}. {a.summary_excerpt}" for a in recent_articles]
        topic_langs = [a.language.code if a.language else "en" for a in recent_articles]
        nmf_out = NMFTopicModeler(n_topics=8).fit_transform(topic_docs, languages=topic_langs)

        topics_by_slug: dict[str, Topic] = {t.slug: t for t in db.query(Topic).all()}
        for t in nmf_out["topics"]:
            if t["slug"] not in topics_by_slug:
                topic_obj = Topic(slug=t["slug"], name=t["name"], top_terms=t["top_terms"])
                db.add(topic_obj)
                db.flush()
                topics_by_slug[t["slug"]] = topic_obj

        for art, art_topics in zip(recent_articles, nmf_out["assignments"]):
            for at in art_topics:
                topic_obj = topics_by_slug.get(at["slug"])
                if not topic_obj:
                    continue
                existing_at = db.query(ArticleTopic).filter_by(article_id=art.id, topic_id=topic_obj.id).first()
                if not existing_at:
                    db.add(
                        ArticleTopic(
                            article_id=art.id,
                            topic_id=topic_obj.id,
                            relevance_score=at["relevance_score"],
                            needs_review=at["needs_review"],
                        )
                    )
        db.commit()

    # Story clustering
    cluster_inputs = []
    for a in recent_articles:
        primary_loc = next((l for l in a.location_links if l.is_primary), None)
        cluster_inputs.append(
            {
                "id": a.id,
                "title": a.title,
                "excerpt": a.summary_excerpt,
                "language": a.language.code if a.language else "en",
                "publisher_name": a.publisher_name,
                "canonical_url": a.canonical_url,
                "published_at": a.published_at,
                "geo_scope": a.geo_scope,
                "district_id": primary_loc.district_id if primary_loc else None,
                "category_slug": a.category.slug if a.category else "latest",
                "is_official_source": a.is_official_source,
                "is_breaking_candidate": a.is_breaking_candidate,
                "sentiment_label": a.sentiment.label if a.sentiment else "Neutral",
            }
        )

    clusters = group_articles_into_story_clusters(cluster_inputs)
    clusters_updated = 0
    for cl in clusters:
        cluster_obj = db.query(StoryCluster).filter_by(cluster_key=cl["cluster_key"]).first()
        if not cluster_obj:
            cluster_obj = StoryCluster(
                cluster_key=cl["cluster_key"],
                headline=cl["headline"][:500],
                summary=cl["summary"],
                primary_category=cl["primary_category"],
                geo_scope=cl["geo_scope"],
                primary_district_id=cl["primary_district_id"],
                event_status=cl["event_status"],
                verification_status=cl["verification_status"],
                source_count=cl["source_count"],
                article_count=cl["article_count"],
                needs_review=cl["needs_review"],
                first_reported_at=cl["first_reported_at"],
                last_updated_at=cl["last_updated_at"],
            )
            db.add(cluster_obj)
            db.flush()
        else:
            cluster_obj.summary = cl["summary"]
            cluster_obj.event_status = cl["event_status"]
            cluster_obj.verification_status = cl["verification_status"]
            cluster_obj.source_count = cl["source_count"]
            cluster_obj.article_count = cl["article_count"]
            cluster_obj.last_updated_at = cl["last_updated_at"]

        for member in cl["members"]:
            art_id = member["article"]["id"]
            existing_ca = db.query(ClusterArticle).filter_by(article_id=art_id).first()
            if not existing_ca:
                db.add(
                    ClusterArticle(
                        cluster_id=cluster_obj.id,
                        article_id=art_id,
                        similarity_score=member["similarity_score"],
                    )
                )
            elif existing_ca.cluster_id != cluster_obj.id:
                existing_ca.cluster_id = cluster_obj.id
                existing_ca.similarity_score = member["similarity_score"]

            # Propagate multi-source status back to member articles
            art_row = db.query(Article).get(art_id)
            if art_row and cl["source_count"] >= 2 and art_row.event_status in ("newly_published", "updated"):
                art_row.event_status = cl["event_status"]

        # Traceable summary & SourceComparison
        existing_sum = db.query(ArticleSummary).filter_by(cluster_id=cluster_obj.id).first()
        if existing_sum:
            existing_sum.summary_text = cl["summary"]
            existing_sum.source_citations = cl["citations"]
        else:
            db.add(
                ArticleSummary(
                    cluster_id=cluster_obj.id,
                    summary_text=cl["summary"],
                    source_citations=cl["citations"],
                    is_ai_generated=True,
                )
            )

        existing_comp = db.query(SourceComparison).filter_by(cluster_id=cluster_obj.id).first()
        if existing_comp:
            existing_comp.common_facts = cl["common_facts"]
            existing_comp.differing_details = cl["differing_details"]
            existing_comp.verification_status = cl["verification_status"]
            existing_comp.evidence_rule = cl["evidence_rule"]
        else:
            db.add(
                SourceComparison(
                    cluster_id=cluster_obj.id,
                    common_facts=cl["common_facts"],
                    differing_details=cl["differing_details"],
                    verification_status=cl["verification_status"],
                    evidence_rule=cl["evidence_rule"],
                )
            )
        clusters_updated += 1

    db.commit()

    # Compute trend snapshots for primary windows
    refresh_trend_snapshots(db, origin_filter=scope_origin)

    # Dispatch deduplicated user alerts
    dispatch_alerts_for_articles(db, [a.id for a in pending_articles], now=now)

    return {"processed": len(pending_articles), "clusters_updated": clusters_updated}


def refresh_trend_snapshots(db: Session, origin_filter: str = "live") -> None:
    """Recompute time-window trend snapshots from actual article timestamps."""
    articles = (
        db.query(Article)
        .filter(Article.record_origin == origin_filter)
        .order_by(Article.published_at.desc())
        .limit(500)
        .all()
    )
    if not articles:
        return

    districts_by_id = {d.id: d.slug for d in db.query(District).all()}
    records = []
    for a in articles:
        primary_loc = next((l for l in a.location_links if l.is_primary), None)
        dist_slug = districts_by_id.get(primary_loc.district_id) if primary_loc and primary_loc.district_id else None
        records.append(
            {
                "id": a.id,
                "published_at": a.published_at,
                "geo_scope": a.geo_scope,
                "district_slug": dist_slug,
                "publisher_name": a.publisher_name,
                "keywords": [k.keyword for k in sorted(a.keywords, key=lambda x: x.tfidf_score, reverse=True)],
            }
        )

    db.query(TrendSnapshot).delete()
    now = datetime.utcnow()
    for win in TIME_WINDOWS:
        for geo in ("all", "tamil_nadu", "india", "world"):
            items = compute_emerging_trends(records, window_label=win, geo_filter=geo, now=now, limit=12)
            for t in items:
                db.add(TrendSnapshot(**t, computed_at=now))
    db.commit()


def ingest_source(db: Session, source: NewsSource, trigger_type: str = "manual", xml_override: str | None = None) -> dict:
    """Ingest a single configured NewsSource and process newly stored articles."""
    now = datetime.utcnow()
    job = IngestionJob(source_id=source.id, status="running", trigger_type=trigger_type, started_at=now)
    db.add(job)
    db.flush()

    source.last_attempt_at = now
    allow_excerpt = source.permission.allow_full_excerpt if source.permission else False

    if xml_override is not None:
        items = parse_feed_xml(xml_override, publisher_name=source.name, allow_full_excerpt=allow_excerpt)
        job.items_fetched = len(items)
        inserted_ids = _store_fetched_items(db, source, items, job)
        source.last_successful_fetch = datetime.utcnow()
        source.last_error = None
        job.status = "completed"
        job.finished_at = datetime.utcnow()
        db.add(
            IngestionLog(
                job_id=job.id,
                source_id=source.id,
                level="INFO",
                message=f"Parsed {len(items)} items from XML feed; inserted {len(inserted_ids)} new articles.",
            )
        )
        db.commit()
    else:
        res = fetch_rss_source(
            feed_url=source.feed_url,
            publisher_name=source.name,
            etag=source.etag,
            last_modified=source.last_modified_header,
            requires_credential=source.requires_credential,
            credential_env_var=source.credential_env_var,
            allow_full_excerpt=allow_excerpt,
        )
        if res.status == "unconfigured":
            job.status = "skipped"
            job.error_message = res.error_message
            job.finished_at = datetime.utcnow()
            source.last_error = res.error_message
            db.add(IngestionLog(job_id=job.id, source_id=source.id, level="WARNING", message=res.error_message or "Unconfigured"))
            db.commit()
            return {"job_id": job.id, "status": "skipped", "inserted": 0, "error": res.error_message}

        if res.status == "error":
            job.status = "failed"
            job.error_message = res.error_message
            job.finished_at = datetime.utcnow()
            source.last_error = res.error_message
            db.add(IngestionLog(job_id=job.id, source_id=source.id, level="ERROR", message=res.error_message or "Fetch failed"))
            db.commit()
            live_broker.publish("source_error", {"source": source.name, "error": res.error_message})
            return {"job_id": job.id, "status": "failed", "inserted": 0, "error": res.error_message}

        if res.status == "not_modified":
            job.status = "completed"
            job.finished_at = datetime.utcnow()
            source.last_successful_fetch = datetime.utcnow()
            source.last_error = None
            db.add(IngestionLog(job_id=job.id, source_id=source.id, level="INFO", message="Feed not modified (HTTP 304)."))
            db.commit()
            return {"job_id": job.id, "status": "not_modified", "inserted": 0}

        job.items_fetched = len(res.items)
        source.etag = res.etag
        source.last_modified_header = res.last_modified
        inserted_ids = _store_fetched_items(db, source, res.items, job)
        source.last_successful_fetch = datetime.utcnow()
        source.last_error = None
        job.status = "completed"
        job.finished_at = datetime.utcnow()
        db.add(
            IngestionLog(
                job_id=job.id,
                source_id=source.id,
                level="INFO",
                message=f"Fetched {len(res.items)} items; inserted {len(inserted_ids)}; skipped {job.duplicates_skipped} duplicates.",
            )
        )
        db.commit()

    nlp_summary = {"processed": 0, "clusters_updated": 0}
    if inserted_ids:
        nlp_summary = process_nlp_incremental(db, article_ids=inserted_ids, origin_filter=source.source_mode)
        live_broker.publish(
            "new_articles",
            {
                "source": source.name,
                "inserted": len(inserted_ids),
                "processed": nlp_summary["processed"],
                "clusters_updated": nlp_summary["clusters_updated"],
            },
        )

    return {
        "job_id": job.id,
        "status": job.status,
        "fetched": job.items_fetched,
        "inserted": job.items_inserted,
        "duplicates_skipped": job.duplicates_skipped,
        "nlp": nlp_summary,
    }


def ingest_all_enabled_sources(db: Session, trigger_type: str = "scheduler", only_due: bool = False) -> list[dict]:
    """Run ingestion across enabled live sources."""
    sources = db.query(NewsSource).filter(NewsSource.is_enabled.is_(True), NewsSource.source_mode == "live").all()
    results = []
    now = datetime.utcnow()
    for src in sources:
        if only_due and src.last_attempt_at:
            elapsed_min = (now - src.last_attempt_at).total_seconds() / 60.0
            if elapsed_min < max(1, src.polling_interval_minutes):
                continue
        results.append({"source": src.slug, **ingest_source(db, src, trigger_type=trigger_type)})
    return results
