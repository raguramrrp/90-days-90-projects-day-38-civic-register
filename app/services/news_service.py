"""Editorial news querying, homepage curation, formatting, and fallback visual assets."""

from __future__ import annotations

from datetime import datetime, timedelta
from sqlalchemy import desc, func, or_
from sqlalchemy.orm import Session, joinedload

from app.database.models import (
    Article,
    ArticleCategory,
    ArticleLocation,
    ClusterArticle,
    District,
    NewsSource,
    StoryCluster,
)

CATEGORY_FALLBACK_IMAGES: dict[str, str] = {
    "tamil-nadu": "/static/img/editorial/tamil-nadu-secretariat.png",
    "politics": "/static/img/editorial/tamil-nadu-secretariat.png",
    "infrastructure": "/static/img/editorial/tamil-nadu-secretariat.png",
    "india": "/static/img/editorial/india-parliament.png",
    "world": "/static/img/editorial/world-un.png",
    "transport": "/static/img/editorial/tn-railway.png",
    "weather": "/static/img/editorial/tn-reservoir.png",
    "environment": "/static/img/editorial/tn-reservoir.png",
    "business": "/static/img/editorial/india-parliament.png",
    "education": "/static/img/editorial/tn-heritage.png",
    "technology": "/static/img/editorial/world-un.png",
    "sports": "/static/img/editorial/tn-heritage.png",
    "public-safety": "/static/img/editorial/tn-reservoir.png",
    "latest": "/static/img/editorial/tamil-nadu-secretariat.png",
}


def format_relative_time(
    dt: datetime,
    now: datetime | None = None,
    compact: bool = False,
    ui_lang: str = "en",
) -> str:
    """Format timestamp cleanly into editorial relative strings (English or Tamil)."""
    ref = now or datetime.utcnow()
    diff = ref - dt
    secs = max(0, int(diff.total_seconds()))
    mins = secs // 60
    hours = secs // 3600
    days = secs // 86400

    if ui_lang == "ta":
        if secs < 60:
            return "சற்று முன்"
        if mins < 60:
            return f"{mins}நி முன்" if compact else f"{mins} நிமிடம் முன்"
        if hours < 24:
            return f"{hours}ம முன்" if compact else f"{hours} மணி முன்"
        if days < 7:
            return f"{days}நா முன்" if compact else f"{days} நாள் முன்"
        return dt.strftime("%b %d, %Y")

    if secs < 60:
        return "Just now"
    if mins < 60:
        return f"{mins}m ago" if compact else f"{mins} min ago"
    if hours < 24:
        if compact:
            return f"{hours}h ago"
        return f"{hours} hour ago" if hours == 1 else f"{hours} hours ago"
    if days < 7:
        return f"{days}d ago" if compact else (f"{days} day ago" if days == 1 else f"{days} days ago")
    return dt.strftime("%b %d, %Y")


def resolve_article_image(article: Article) -> str:
    """Return article's original image URL or clean editorial plate matching its category/scope."""
    if article.image_url and article.image_url.startswith(("http://", "https://", "/")):
        return article.image_url
    cat_slug = article.category.slug if article.category else "latest"
    if cat_slug in CATEGORY_FALLBACK_IMAGES:
        return CATEGORY_FALLBACK_IMAGES[cat_slug]
    if article.geo_scope == "world":
        return CATEGORY_FALLBACK_IMAGES["world"]
    if article.geo_scope == "tamil_nadu":
        return CATEGORY_FALLBACK_IMAGES["tamil-nadu"]
    return CATEGORY_FALLBACK_IMAGES["india"]


def serialize_article_card(
    article: Article,
    districts_by_id: dict[int, District] | None = None,
    now: datetime | None = None,
    ui_lang: str = "en",
) -> dict:
    """Convert an Article ORM object into a template & API friendly dictionary."""
    from app.web.i18n import get_translations

    t = get_translations(ui_lang)
    primary_loc = next((l for l in article.location_links if l.is_primary), None)
    dist_name = None
    dist_slug = None
    precision = "unknown"
    if primary_loc:
        precision = primary_loc.precision_level
        if primary_loc.district_id:
            if districts_by_id and primary_loc.district_id in districts_by_id:
                d = districts_by_id[primary_loc.district_id]
                dist_name = d.tamil_name if (ui_lang == "ta" and d.tamil_name) else d.name
                dist_slug = d.slug
            elif primary_loc.district:
                d = primary_loc.district
                dist_name = d.tamil_name if (ui_lang == "ta" and d.tamil_name) else d.name
                dist_slug = d.slug
        elif primary_loc.matched_term:
            if primary_loc.precision_level == "state_level":
                dist_name = "தமிழ்நாடு" if ui_lang == "ta" else "Tamil Nadu"
            else:
                dist_name = primary_loc.matched_term

    if not dist_name:
        if article.geo_scope == "tamil_nadu":
            dist_name = "தமிழ்நாடு" if ui_lang == "ta" else "Tamil Nadu"
        elif article.geo_scope == "world":
            dist_name = "உலகம்" if ui_lang == "ta" else "Global"
        else:
            dist_name = "இந்தியா" if ui_lang == "ta" else "India"

    cat_slug = article.category.slug if article.category else "latest"
    cat_name = t.get(f"cat_{cat_slug}", article.category.name if article.category else "Latest")
    precision_label = t.get(f"precision_{precision}", precision.replace("_", " ").title())
    status_label = t.get(f"status_{article.event_status}", article.event_status.replace("_", " ").title())

    return {
        "id": article.id,
        "title": article.title,
        "original_title": article.title,
        "subtitle": article.subtitle,
        "excerpt": article.summary_excerpt,
        "publisher": article.publisher_name,
        "canonical_url": article.canonical_url,
        "image_url": resolve_article_image(article),
        "fallback_image": CATEGORY_FALLBACK_IMAGES.get(cat_slug, "/static/img/editorial/tamil-nadu-secretariat.png"),
        "category": cat_name,
        "category_slug": cat_slug,
        "geo_scope": article.geo_scope,
        "location_label": dist_name,
        "district_slug": dist_slug,
        "location_precision": precision,
        "location_precision_label": precision_label,
        "event_status": article.event_status,
        "event_status_label": status_label,
        "is_official_source": article.is_official_source,
        "record_origin": article.record_origin,
        "published_at": article.published_at,
        "published_date_str": article.published_at.strftime("%b %d, %Y").replace(" 0", " "),
        "relative_time": format_relative_time(article.published_at, now=now, compact=False, ui_lang=ui_lang),
        "compact_time": format_relative_time(article.published_at, now=now, compact=True, ui_lang=ui_lang),
        "ingested_at": article.ingested_at,
        "language": article.language.code if article.language else "en",
        "is_translated": False,
        "sentiment": article.sentiment.label if article.sentiment else "Neutral",
        "sentiment_confidence": article.sentiment.confidence if article.sentiment else 0.5,
    }


def query_articles(
    db: Session,
    *,
    category_slug: str | None = None,
    geo_scope: str | None = None,
    district_slug: str | None = None,
    source_slug: str | None = None,
    language_code: str | None = None,
    search_q: str | None = None,
    date_from: datetime | None = None,
    date_to: datetime | None = None,
    sort_by: str = "latest",
    origin: str = "live",
    ui_lang: str = "en",
    page: int = 1,
    per_page: int = 18,
) -> dict:
    """Paginated filtered query over real stored articles."""
    from app.database.models import ArticleLanguage

    q = (
        db.query(Article)
        .options(
            joinedload(Article.category),
            joinedload(Article.language),
            joinedload(Article.sentiment),
            joinedload(Article.location_links).joinedload(ArticleLocation.district),
        )
        .filter(Article.record_origin == origin)
    )

    if category_slug and category_slug != "latest":
        q = q.join(ArticleCategory, Article.category_id == ArticleCategory.id).filter(
            ArticleCategory.slug == category_slug
        )

    if geo_scope:
        q = q.filter(Article.geo_scope == geo_scope)

    if district_slug:
        q = q.join(ArticleLocation, Article.id == ArticleLocation.article_id).join(
            District, ArticleLocation.district_id == District.id
        ).filter(District.slug == district_slug)

    if source_slug:
        q = q.join(NewsSource, Article.source_id == NewsSource.id).filter(NewsSource.slug == source_slug)

    if language_code and language_code in ("en", "ta", "hi"):
        q = q.join(ArticleLanguage, Article.language_id == ArticleLanguage.id).filter(
            ArticleLanguage.code == language_code
        )

    if search_q and search_q.strip():
        pattern = f"%{search_q.strip()}%"
        q = q.filter(
            or_(
                Article.title.ilike(pattern),
                Article.summary_excerpt.ilike(pattern),
                Article.publisher_name.ilike(pattern),
            )
        )

    if date_from:
        q = q.filter(Article.published_at >= date_from)
    if date_to:
        q = q.filter(Article.published_at <= date_to)

    total = q.count()
    if sort_by == "relevance" and search_q:
        # Prioritize title matches then latest
        q = q.order_by(Article.title.ilike(f"%{search_q.strip()}%").desc(), Article.published_at.desc())
    else:
        q = q.order_by(Article.published_at.desc(), Article.id.desc())

    offset = max(0, (page - 1) * per_page)
    rows = q.offset(offset).limit(per_page).all()
    districts_by_id = {d.id: d for d in db.query(District).all()}
    now = datetime.utcnow()

    from app.services.translation_service import localize_article_cards

    items = [serialize_article_card(r, districts_by_id=districts_by_id, now=now, ui_lang=ui_lang) for r in rows]
    items = localize_article_cards(db, items, ui_lang=ui_lang)

    return {
        "items": items,
        "total": total,
        "page": page,
        "per_page": per_page,
        "total_pages": max(1, (total + per_page - 1) // per_page),
    }


def get_homepage_payload(
    db: Session,
    origin: str = "live",
    selected_district: str = "tirunelveli",
    ui_lang: str = "en",
) -> dict:
    """Build structured sections matching the CIVIC REGISTER editorial homepage."""
    from app.database.models import ArticleLanguage

    districts_by_id = {d.id: d for d in db.query(District).all()}
    now = datetime.utcnow()

    def _base_query():
        return (
            db.query(Article)
            .options(
                joinedload(Article.category),
                joinedload(Article.language),
                joinedload(Article.sentiment),
                joinedload(Article.location_links).joinedload(ArticleLocation.district),
            )
            .filter(Article.record_origin == origin)
        )

    pref_lang = db.query(ArticleLanguage).filter_by(code=ui_lang).first()
    en_lang = db.query(ArticleLanguage).filter_by(code="en").first()

    def _scope_articles(scope: str | None = None, limit: int = 40) -> list[Article]:
        q = _base_query()
        if scope:
            q = q.filter(Article.geo_scope == scope)
        if pref_lang:
            preferred = q.filter(Article.language_id == pref_lang.id).order_by(Article.published_at.desc(), Article.id.desc()).limit(limit).all()
            if len(preferred) >= 6 or (scope in ("india", "world") and len(preferred) >= 1):
                return preferred
            if preferred and ui_lang == "ta":
                # Supplement with English only if Tamil count is small for a block
                extra = (
                    q.filter(Article.language_id != pref_lang.id)
                    .order_by(Article.published_at.desc(), Article.id.desc())
                    .limit(max(0, limit - len(preferred)))
                    .all()
                )
                return preferred + extra
        if en_lang and ui_lang == "en":
            q_en = q.filter(Article.language_id == en_lang.id).order_by(Article.published_at.desc(), Article.id.desc()).limit(limit).all()
            if q_en:
                return q_en
        return q.order_by(Article.published_at.desc(), Article.id.desc()).limit(limit).all()

    all_recent = _scope_articles(None, limit=40)
    if not all_recent:
        return {
            "has_articles": False,
            "lead_story": None,
            "top_stories": [],
            "state_briefing": [],
            "across_tamil_nadu": [],
            "india_world": [],
            "selected_district": selected_district,
        }

    tn_articles = _scope_articles("tamil_nadu", limit=50)
    india_articles = _scope_articles("india", limit=20)
    world_articles = _scope_articles("world", limit=20)

    # Lead story: prefer recent Tamil Nadu governance/civic/infrastructure article (or Tamil lead in ta mode)
    lead_obj = next(
        (
            a for a in tn_articles
            if a.category and a.category.slug in ("tamil-nadu", "politics", "infrastructure", "transport", "weather")
        ),
        None,
    ) or (tn_articles[0] if tn_articles else all_recent[0])

    used_ids = {lead_obj.id}
    lead_story = serialize_article_card(lead_obj, districts_by_id=districts_by_id, now=now, ui_lang=ui_lang)

    # Top Stories (5 items excluding lead)
    top_objs: list[Article] = []
    for a in all_recent:
        if a.id in used_ids:
            continue
        top_objs.append(a)
        used_ids.add(a.id)
        if len(top_objs) >= 5:
            break
    top_stories = [serialize_article_card(a, districts_by_id=districts_by_id, now=now, ui_lang=ui_lang) for a in top_objs]

    # State Briefing (6 regional TN items across distinct districts where available)
    briefing_objs: list[Article] = []
    seen_districts: set[str] = set()
    for a in tn_articles:
        if a.id in used_ids:
            continue
        card = serialize_article_card(a, districts_by_id=districts_by_id, now=now, ui_lang=ui_lang)
        if not card["district_slug"]:
            continue
        d_key = card["district_slug"]
        if d_key not in seen_districts:
            seen_districts.add(d_key)
            briefing_objs.append(a)
            used_ids.add(a.id)
        if len(briefing_objs) >= 6:
            break
    if len(briefing_objs) < 6:
        for a in tn_articles:
            if a.id not in used_ids:
                briefing_objs.append(a)
                used_ids.add(a.id)
            if len(briefing_objs) >= 6:
                break
    state_briefing = [serialize_article_card(a, districts_by_id=districts_by_id, now=now, ui_lang=ui_lang) for a in briefing_objs]

    # Across Tamil Nadu (3 horizontal cards from Tamil Nadu regional coverage)
    across_objs: list[Article] = []
    seen_across_dist: set[str] = set()
    for a in tn_articles:
        if a.id in used_ids:
            continue
        card = serialize_article_card(a, districts_by_id=districts_by_id, now=now, ui_lang=ui_lang)
        d_key = card["district_slug"] or str(a.id)
        if d_key not in seen_across_dist:
            seen_across_dist.add(d_key)
            across_objs.append(a)
            used_ids.add(a.id)
        if len(across_objs) >= 3:
            break
    if len(across_objs) < 3:
        for a in tn_articles:
            if a.id not in used_ids:
                across_objs.append(a)
                used_ids.add(a.id)
            if len(across_objs) >= 3:
                break
    across_tamil_nadu = [serialize_article_card(a, districts_by_id=districts_by_id, now=now, ui_lang=ui_lang) for a in across_objs]

    # India & World (2 horizontal cards: 1 India + 1 World)
    india_pick = next((a for a in india_articles if a.id not in used_ids), None)
    world_pick = next((a for a in world_articles if a.id not in used_ids), None)
    iw_objs = [x for x in (india_pick, world_pick) if x is not None]
    for a in all_recent:
        if len(iw_objs) >= 2:
            break
        if a.id not in used_ids and a not in iw_objs:
            iw_objs.append(a)
    india_world = [serialize_article_card(a, districts_by_id=districts_by_id, now=now, ui_lang=ui_lang) for a in iw_objs]

    from app.services.translation_service import localize_article_cards

    all_cards = [lead_story] + top_stories + state_briefing + across_tamil_nadu + india_world
    localize_article_cards(db, all_cards, ui_lang=ui_lang)

    return {
        "has_articles": True,
        "lead_story": lead_story,
        "top_stories": top_stories,
        "state_briefing": state_briefing,
        "across_tamil_nadu": across_tamil_nadu,
        "india_world": india_world,
        "selected_district": selected_district,
    }
