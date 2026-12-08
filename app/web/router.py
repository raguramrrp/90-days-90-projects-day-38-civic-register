"""All 28 CIVIC REGISTER editorial web routes."""

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.config import current_edition_label, current_ist_now, get_settings
from app.web.i18n import LANG_COOKIE_NAME, get_translations, resolve_ui_lang, translate_edition_label
from app.database.models import (
    Article,
    ArticleCategory,
    ArticleEntity,
    ArticleLocation,
    ArticleSummary,
    ArticleTopic,
    AuditLog,
    ClusterArticle,
    District,
    ExtractedKeyword,
    IngestionJob,
    IngestionLog,
    NamedEntity,
    NewsSource,
    Notification,
    SavedArticle,
    SourceComparison,
    StoryCluster,
    Topic,
    TrendSnapshot,
    User,
    UserPreference,
    UserSubscription,
)
from app.database.session import get_db
from app.services.auth_service import get_current_user
from app.services.news_service import (
    get_homepage_payload,
    query_articles,
    serialize_article_card,
)

TEMPLATES_DIR = Path(__file__).resolve().parent / "templates"
templates = Jinja2Templates(directory=str(TEMPLATES_DIR))

router = APIRouter(tags=["web"])


def _base_context(
    request: Request,
    db: Session,
    user: User | None,
    active_nav: str = "latest",
    search_query: str = "",
) -> dict:
    ui_lang = resolve_ui_lang(request)
    t = get_translations(ui_lang)
    now_ist = current_ist_now()
    districts = db.query(District).order_by(District.name.asc()).all()
    unread_notifs: list[Notification] = []
    unread_count = 0
    if user:
        unread_notifs = (
            db.query(Notification)
            .filter_by(user_id=user.id)
            .order_by(Notification.created_at.desc())
            .limit(8)
            .all()
        )
        unread_count = sum(1 for n in unread_notifs if not n.is_read)

    edition_en = current_edition_label(now_ist)
    return {
        "request": request,
        "current_user": user,
        "active_nav": active_nav,
        "search_query": search_query,
        "ui_lang": ui_lang,
        "t": t,
        "edition_date": now_ist.strftime("%a, %b %d, %Y").replace(" 0", " "),
        "edition_label": translate_edition_label(edition_en, ui_lang),
        "nav_districts": districts,
        "recent_notifications": unread_notifs,
        "unread_notifications_count": unread_count,
    }


@router.get("/lang/{lang_code}")
def switch_language_redirect(
    lang_code: str,
    request: Request,
    db: Session = Depends(get_db),
    user: User | None = Depends(get_current_user),
):
    """Switch UI language via direct navigation and redirect back."""
    code = lang_code.strip().lower()
    if code not in ("en", "ta"):
        code = "en"
    if user:
        pref = db.query(UserPreference).filter_by(user_id=user.id).first()
        if not pref:
            pref = UserPreference(user_id=user.id, preferred_language=code)
            db.add(pref)
        else:
            pref.preferred_language = code
        db.commit()
    referer = request.headers.get("referer") or "/"
    resp = RedirectResponse(url=referer, status_code=302)
    resp.set_cookie(key=LANG_COOKIE_NAME, value=code, httponly=False, samesite="lax", max_age=31536000)
    return resp


def _render_feed_page(
    request: Request,
    db: Session,
    user: User | None,
    *,
    active_nav: str,
    page_title: str,
    page_kicker: str,
    category_slug: str | None = None,
    geo_scope: str | None = None,
    q: str = "",
    district: str = "",
    source: str = "",
    article_lang: str = "",
    date_from: str = "",
    date_to: str = "",
    sort: str = "latest",
    page: int = 1,
) -> HTMLResponse:
    ui_lang = resolve_ui_lang(request)
    effective_article_lang = article_lang or ("ta" if ui_lang == "ta" else "")
    dt_from = datetime.fromisoformat(date_from) if date_from else None
    dt_to = datetime.fromisoformat(date_to) if date_to else None
    result = query_articles(
        db,
        category_slug=category_slug,
        geo_scope=geo_scope,
        district_slug=district or None,
        source_slug=source or None,
        language_code=effective_article_lang or None,
        search_q=q or None,
        date_from=dt_from,
        date_to=dt_to,
        sort_by=sort,
        ui_lang=ui_lang,
        page=page,
        per_page=18,
    )
    # If user switched UI to Tamil and a niche feed has 0 Tamil articles, show all articles in that section gracefully
    if effective_article_lang == "ta" and not article_lang and result["total"] == 0:
        result = query_articles(
            db,
            category_slug=category_slug,
            geo_scope=geo_scope,
            district_slug=district or None,
            source_slug=source or None,
            search_q=q or None,
            date_from=dt_from,
            date_to=dt_to,
            sort_by=sort,
            ui_lang=ui_lang,
            page=page,
            per_page=18,
        )
        effective_article_lang = ""

    all_sources = db.query(NewsSource).order_by(NewsSource.name.asc()).all()
    ctx = _base_context(request, db, user, active_nav=active_nav, search_query=q)
    ctx.update(
        {
            "page_title": page_title,
            "page_kicker": page_kicker,
            "current_path": request.url.path,
            "result": result,
            "all_sources": all_sources,
            "filters": {
                "q": q,
                "district": district,
                "source": source,
                "article_lang": effective_article_lang,
                "date_from": date_from,
                "date_to": date_to,
                "sort": sort,
            },
        }
    )
    return templates.TemplateResponse(request, "feed.html", ctx)


@router.get("/", response_class=HTMLResponse)
def home_page(request: Request, db: Session = Depends(get_db), user: User | None = Depends(get_current_user)):
    ui_lang = resolve_ui_lang(request)
    home_data = get_homepage_payload(db, origin="live", selected_district="tirunelveli", ui_lang=ui_lang)
    ctx = _base_context(request, db, user, active_nav="latest")
    ctx["home"] = home_data
    return templates.TemplateResponse(request, "home.html", ctx)


@router.get("/search", response_class=HTMLResponse)
def search_page(
    request: Request,
    q: str = "",
    district: str = "",
    source: str = "",
    article_lang: str = "",
    date_from: str = "",
    date_to: str = "",
    sort: str = "relevance",
    page: int = Query(default=1, ge=1),
    db: Session = Depends(get_db),
    user: User | None = Depends(get_current_user),
):
    ui_lang = resolve_ui_lang(request)
    title = (f"தேடல் முடிவுகள்{': ' + q if q else ''}") if ui_lang == "ta" else (f"Search Results{': ' + q if q else ''}")
    kicker = "செய்தித் தேடல்" if ui_lang == "ta" else "Archive & Live Index Search"
    return _render_feed_page(
        request, db, user,
        active_nav="latest",
        page_title=title,
        page_kicker=kicker,
        q=q, district=district, source=source, article_lang=article_lang, date_from=date_from, date_to=date_to, sort=sort, page=page,
    )


SECTION_ROUTES = [
    ("/tamil-nadu", "tamil-nadu", "Tamil Nadu News", "Statewide Coverage", "தமிழ்நாடு செய்திகள்", "மாநில அளவிலான செய்திகள்", None, "tamil_nadu"),
    ("/india", "india", "India National News", "National Desk", "இந்திய தேசிய செய்திகள்", "தேசியப் பிரிவு", None, "india"),
    ("/world", "world", "World News", "International Desk", "உலகச் செய்திகள்", "சர்வதேசப் பிரிவு", None, "world"),
    ("/politics", "politics", "Politics & Government", "Legislative & Policy Desk", "அரசியல் & அரசு", "சட்டமன்றம் & கொள்கைகள்", "politics", None),
    ("/business", "business", "Business & Economy", "Markets & Industry", "வணிகம் & பொருளாதாரம்", "சந்தை & தொழில்", "business", None),
    ("/education", "education", "Education", "Schools, Universities & Policy", "கல்வி", "பள்ளிகள், பல்கலைக்கழகங்கள் & கொள்கை", "education", None),
    ("/weather", "weather", "Weather & Climate", "IMD Bulletins & Reservoirs", "வானிலை & பருவநிலை", "வானிலை எச்சரிக்கை & நீர்த்தேக்கங்கள்", "weather", None),
    ("/sports", "sports", "Sports", "State, National & Global Sport", "விளையாட்டு", "மாநில, தேசிய மற்றும் உலக விளையாட்டு", "sports", None),
    ("/technology", "india", "Science & Technology", "Innovation, Space & Digital", "அறிவியல் & தொழில்நுட்பம்", "புதுமை, விண்வெளி & டிஜிட்டல்", "technology", None),
    ("/transport", "tamil-nadu", "Transport & Transit", "Railways, Metro & Highways", "போக்குவரத்து & சாலை", "ரயில், மெட்ரோ & நெடுஞ்சாலை", "transport", None),
    ("/infrastructure", "tamil-nadu", "Infrastructure", "Public Works, Energy & Ports", "உள்கட்டமைப்பு", "பொதுப்பணி, மின்சாரம் & துறைமுகம்", "infrastructure", None),
    ("/public-safety", "tamil-nadu", "Public Safety", "Civic Safety & Advisories", "பொதுப் பாதுகாப்பு", "குடிமை பாதுகாப்பு & எச்சரிக்கை", "public-safety", None),
    ("/environment", "tamil-nadu", "Environment & Water", "Ecology & Water Resources", "சுற்றுச்சூழல் & நீர் வளம்", "சூழலியல் & நீர்நிலைகள்", "environment", None),
]

for _path, _nav, _title, _kicker, _title_ta, _kicker_ta, _cat, _scope in SECTION_ROUTES:
    def _make_handler(nav_key=_nav, title=_title, kicker=_kicker, title_ta=_title_ta, kicker_ta=_kicker_ta, cat=_cat, scope=_scope):
        def _handler(
            request: Request,
            q: str = "",
            district: str = "",
            source: str = "",
            article_lang: str = "",
            date_from: str = "",
            date_to: str = "",
            sort: str = "latest",
            page: int = Query(default=1, ge=1),
            db: Session = Depends(get_db),
            user: User | None = Depends(get_current_user),
        ):
            ui_lang = resolve_ui_lang(request)
            return _render_feed_page(
                request, db, user,
                active_nav=nav_key,
                page_title=title_ta if ui_lang == "ta" else title,
                page_kicker=kicker_ta if ui_lang == "ta" else kicker,
                category_slug=cat,
                geo_scope=scope,
                q=q, district=district, source=source, article_lang=article_lang, date_from=date_from, date_to=date_to, sort=sort, page=page,
            )
        return _handler

    router.add_api_route(_path, _make_handler(), methods=["GET"], response_class=HTMLResponse)


@router.get("/districts", response_class=HTMLResponse)
def districts_directory(request: Request, db: Session = Depends(get_db), user: User | None = Depends(get_current_user)):
    districts = db.query(District).order_by(District.name.asc()).all()
    counts = dict(
        db.query(ArticleLocation.district_id, func.count(ArticleLocation.article_id))
        .join(Article, Article.id == ArticleLocation.article_id)
        .filter(Article.record_origin == "live", ArticleLocation.district_id.isnot(None))
        .group_by(ArticleLocation.district_id)
        .all()
    )
    ctx = _base_context(request, db, user, active_nav="districts")
    ctx["districts"] = [
        {
            "canonical_code": d.canonical_code,
            "slug": d.slug,
            "name": d.name,
            "tamil_name": d.tamil_name,
            "region_zone": d.region_zone,
            "headquarters": d.headquarters,
            "article_count": counts.get(d.id, 0),
        }
        for d in districts
    ]
    return templates.TemplateResponse(request, "districts.html", ctx)


@router.get("/district/{slug}", response_class=HTMLResponse)
def district_detail(
    request: Request,
    slug: str,
    category: str | None = None,
    page: int = Query(default=1, ge=1),
    db: Session = Depends(get_db),
    user: User | None = Depends(get_current_user),
):
    ui_lang = resolve_ui_lang(request)
    dist = db.query(District).filter_by(slug=slug).first()
    if not dist:
        raise HTTPException(status_code=404, detail="District not found.")
    result = query_articles(db, district_slug=slug, category_slug=category, ui_lang=ui_lang, page=page, per_page=15)
    kw_rows = (
        db.query(ExtractedKeyword.keyword, func.count(ExtractedKeyword.id))
        .join(ArticleLocation, ExtractedKeyword.article_id == ArticleLocation.article_id)
        .filter(ArticleLocation.district_id == dist.id)
        .group_by(ExtractedKeyword.keyword)
        .order_by(func.count(ExtractedKeyword.id).desc())
        .limit(12)
        .all()
    )
    ctx = _base_context(request, db, user, active_nav="districts")
    ctx.update(
        {
            "district": dist,
            "district_display_name": dist.tamil_name if (ui_lang == "ta" and dist.tamil_name) else dist.name,
            "zone_display_name": ctx["t"].get(f"zone_{dist.region_zone}", dist.region_zone),
            "result": result,
            "selected_cat": category or "",
            "district_keywords": kw_rows,
        }
    )
    return templates.TemplateResponse(request, "district_detail.html", ctx)


@router.get("/article/{article_id}", response_class=HTMLResponse)
def article_detail_page(
    request: Request,
    article_id: int,
    db: Session = Depends(get_db),
    user: User | None = Depends(get_current_user),
):
    from app.services.translation_service import localize_article_cards, translate_text_en_to_ta

    ui_lang = resolve_ui_lang(request)
    art = db.query(Article).filter_by(id=article_id).first()
    if not art:
        raise HTTPException(status_code=404, detail="Article not found.")
    card = serialize_article_card(art, ui_lang=ui_lang)
    localize_article_cards(db, [card], ui_lang=ui_lang)

    entities = (
        db.query(NamedEntity.name, NamedEntity.entity_type, ArticleEntity.mentions)
        .join(ArticleEntity, ArticleEntity.entity_id == NamedEntity.id)
        .filter(ArticleEntity.article_id == art.id)
        .all()
    )
    ca = db.query(ClusterArticle).filter_by(article_id=art.id).first()
    cluster = db.query(StoryCluster).filter_by(id=ca.cluster_id).first() if ca else None
    summary_obj = db.query(ArticleSummary).filter_by(cluster_id=cluster.id).first() if cluster else None
    related = (
        db.query(Article)
        .filter(Article.id != art.id, Article.category_id == art.category_id, Article.record_origin == "live")
        .order_by(Article.published_at.desc())
        .limit(5)
        .all()
    )
    related_cards = localize_article_cards(
        db, [serialize_article_card(r, ui_lang=ui_lang) for r in related], ui_lang=ui_lang
    )
    raw_text = art.content.cleaned_text if art.content else art.summary_excerpt
    if ui_lang == "ta" and card.get("language") == "en" and card.get("excerpt"):
        raw_text = card["excerpt"]

    ai_summary_text = summary_obj.summary_text if summary_obj else None
    if ui_lang == "ta" and ai_summary_text and card.get("language") == "en":
        ai_summary_text = translate_text_en_to_ta(ai_summary_text) or ai_summary_text

    is_saved = bool(user and db.query(SavedArticle).filter_by(user_id=user.id, article_id=art.id).first())
    ctx = _base_context(request, db, user, active_nav=card["category_slug"] if card["category_slug"] in ("politics", "business", "education", "weather", "sports") else "latest")
    ctx.update(
        {
            "article": card,
            "raw_text": raw_text,
            "keywords": art.keywords,
            "entities": [{"name": n, "type": t, "mentions": m} for n, t, m in entities],
            "cluster": cluster,
            "ai_summary": ai_summary_text,
            "ai_citations": summary_obj.source_citations if summary_obj else [],
            "related_articles": related_cards,
            "is_saved": is_saved,
        }
    )
    return templates.TemplateResponse(request, "article_detail.html", ctx)


@router.get("/breaking", response_class=HTMLResponse)
def breaking_page(request: Request, db: Session = Depends(get_db), user: User | None = Depends(get_current_user)):
    clusters = (
        db.query(StoryCluster)
        .filter(StoryCluster.event_status.in_(["breaking", "developing", "updated"]))
        .order_by(StoryCluster.last_updated_at.desc())
        .limit(24)
        .all()
    )
    last_sync = db.query(func.max(NewsSource.last_successful_fetch)).scalar()
    ctx = _base_context(request, db, user, active_nav="tamil-nadu")
    ctx["clusters"] = clusters
    ctx["last_sync_str"] = last_sync.strftime("%Y-%m-%d %H:%M UTC") if last_sync else "No completed sync yet"
    return templates.TemplateResponse(request, "breaking.html", ctx)


@router.get("/live", response_class=HTMLResponse)
def live_monitor_page(request: Request, db: Session = Depends(get_db), user: User | None = Depends(get_current_user)):
    from app.api.live import get_live_snapshot
    from app.services.translation_service import localize_article_cards

    ui_lang = resolve_ui_lang(request)
    feed = get_live_snapshot(db)
    if ui_lang == "ta" and feed.get("articles"):
        localize_article_cards(db, feed["articles"], ui_lang="ta")
    ctx = _base_context(request, db, user, active_nav="tamil-nadu")
    ctx["feed"] = feed
    return templates.TemplateResponse(request, "live.html", ctx)


@router.get("/map", response_class=HTMLResponse)
def map_page(
    request: Request,
    district: str = "all",
    db: Session = Depends(get_db),
    user: User | None = Depends(get_current_user),
):
    ctx = _base_context(request, db, user, active_nav="tamil-nadu")
    ctx["categories"] = db.query(ArticleCategory).order_by(ArticleCategory.nav_order.asc()).all()
    ctx["selected_district"] = district
    return templates.TemplateResponse(request, "map.html", ctx)


@router.get("/topics", response_class=HTMLResponse)
def topics_page(request: Request, db: Session = Depends(get_db), user: User | None = Depends(get_current_user)):
    topics = db.query(Topic).order_by(Topic.updated_at.desc()).all()
    counts = dict(db.query(ArticleTopic.topic_id, func.count(ArticleTopic.article_id)).group_by(ArticleTopic.topic_id).all())
    ctx = _base_context(request, db, user, active_nav="india")
    ctx["topics"] = [
        {"name": t.name, "top_terms": t.top_terms, "model_name": t.model_name, "article_count": counts.get(t.id, 0)}
        for t in topics
    ]
    return templates.TemplateResponse(request, "topics.html", ctx)


@router.get("/trends", response_class=HTMLResponse)
def trends_page(
    request: Request,
    window: str = "24h",
    geo: str = "all",
    db: Session = Depends(get_db),
    user: User | None = Depends(get_current_user),
):
    rows = (
        db.query(TrendSnapshot)
        .filter(TrendSnapshot.window_label == window, TrendSnapshot.geo_filter == geo)
        .order_by(TrendSnapshot.is_emerging.desc(), TrendSnapshot.growth_rate.desc(), TrendSnapshot.article_count.desc())
        .all()
    )
    trends_json = json.dumps(
        [
            {"topic_term": r.topic_term, "article_count": r.article_count, "previous_count": r.previous_count}
            for r in rows
        ]
    )
    ctx = _base_context(request, db, user, active_nav="india")
    ctx.update({"window": window, "geo": geo, "trends": rows, "trends_json": trends_json})
    return templates.TemplateResponse(request, "trends.html", ctx)


@router.get("/clusters", response_class=HTMLResponse)
def clusters_page(request: Request, db: Session = Depends(get_db), user: User | None = Depends(get_current_user)):
    clusters = db.query(StoryCluster).order_by(StoryCluster.source_count.desc(), StoryCluster.last_updated_at.desc()).limit(40).all()
    ctx = _base_context(request, db, user, active_nav="india")
    ctx["clusters"] = clusters
    return templates.TemplateResponse(request, "clusters.html", ctx)


@router.get("/compare", response_class=HTMLResponse)
def compare_index(request: Request, db: Session = Depends(get_db), user: User | None = Depends(get_current_user)):
    top_cluster = db.query(StoryCluster).order_by(StoryCluster.source_count.desc(), StoryCluster.last_updated_at.desc()).first()
    if top_cluster:
        return compare_cluster_page(request, top_cluster.id, db=db, user=user)
    ctx = _base_context(request, db, user, active_nav="india")
    ctx["cluster"] = None
    return templates.TemplateResponse(request, "compare.html", ctx)


@router.get("/compare/{cluster_id}", response_class=HTMLResponse)
def compare_cluster_page(
    request: Request,
    cluster_id: int,
    db: Session = Depends(get_db),
    user: User | None = Depends(get_current_user),
):
    from app.api.intelligence import get_cluster_detail

    try:
        detail = get_cluster_detail(cluster_id, db=db)
    except HTTPException:
        raise
    ctx = _base_context(request, db, user, active_nav="india")
    ctx["cluster"] = detail
    return templates.TemplateResponse(request, "compare.html", ctx)


@router.get("/saved", response_class=HTMLResponse)
def saved_articles_page(request: Request, db: Session = Depends(get_db), user: User | None = Depends(get_current_user)):
    from app.services.translation_service import localize_article_cards

    ui_lang = resolve_ui_lang(request)
    items = []
    if user:
        saved_rows = (
            db.query(Article)
            .join(SavedArticle, SavedArticle.article_id == Article.id)
            .filter(SavedArticle.user_id == user.id)
            .order_by(SavedArticle.saved_at.desc())
            .all()
        )
        items = localize_article_cards(
            db, [serialize_article_card(a, ui_lang=ui_lang) for a in saved_rows], ui_lang=ui_lang
        )
    ctx = _base_context(request, db, user, active_nav="latest")
    ctx["items"] = items
    return templates.TemplateResponse(request, "saved.html", ctx)


@router.get("/alerts", response_class=HTMLResponse)
def alerts_page(request: Request, db: Session = Depends(get_db), user: User | None = Depends(get_current_user)):
    subs = db.query(UserSubscription).filter_by(user_id=user.id).all() if user else []
    notifs = db.query(Notification).filter_by(user_id=user.id).order_by(Notification.created_at.desc()).limit(30).all() if user else []
    ctx = _base_context(request, db, user, active_nav="latest")
    ctx.update({"subscriptions": subs, "notifications": notifs})
    return templates.TemplateResponse(request, "alerts.html", ctx)


@router.get("/profile", response_class=HTMLResponse)
def profile_page(request: Request, db: Session = Depends(get_db), user: User | None = Depends(get_current_user)):
    pref = db.query(UserPreference).filter_by(user_id=user.id).first() if user else None
    ctx = _base_context(request, db, user, active_nav="latest")
    ctx["pref"] = pref
    return templates.TemplateResponse(request, "profile.html", ctx)


def _is_admin_user(user: User | None) -> bool:
    return bool(user and user.role and user.role.name in ("admin", "editor"))


@router.get("/admin", response_class=HTMLResponse)
def admin_overview_page(request: Request, db: Session = Depends(get_db), user: User | None = Depends(get_current_user)):
    is_admin = _is_admin_user(user)
    stats = {
        "articles": db.query(func.count(Article.id)).filter(Article.record_origin == "live").scalar() or 0,
        "enabled_sources": db.query(func.count(NewsSource.id)).filter(NewsSource.is_enabled.is_(True)).scalar() or 0,
        "clusters": db.query(func.count(StoryCluster.id)).scalar() or 0,
        "districts_covered": db.query(func.count(func.distinct(ArticleLocation.district_id))).filter(ArticleLocation.district_id.isnot(None)).scalar() or 0,
    }
    audit_logs = db.query(AuditLog).order_by(AuditLog.created_at.desc()).limit(25).all() if is_admin else []
    ctx = _base_context(request, db, user, active_nav="latest")
    ctx.update({"is_admin": is_admin, "stats": stats, "audit_logs": audit_logs})
    return templates.TemplateResponse(request, "admin_overview.html", ctx)


@router.get("/admin/sources", response_class=HTMLResponse)
def admin_sources_page(request: Request, db: Session = Depends(get_db), user: User | None = Depends(get_current_user)):
    is_admin = _is_admin_user(user)
    sources = db.query(NewsSource).order_by(NewsSource.name.asc()).all() if is_admin else []
    categories = db.query(ArticleCategory).order_by(ArticleCategory.nav_order.asc()).all()
    ctx = _base_context(request, db, user, active_nav="latest")
    ctx.update({"is_admin": is_admin, "sources": sources, "categories": categories})
    return templates.TemplateResponse(request, "admin_sources.html", ctx)


@router.get("/admin/ingestion", response_class=HTMLResponse)
def admin_ingestion_page(request: Request, db: Session = Depends(get_db), user: User | None = Depends(get_current_user)):
    is_admin = _is_admin_user(user)
    jobs = db.query(IngestionJob).order_by(IngestionJob.started_at.desc()).limit(35).all() if is_admin else []
    logs = db.query(IngestionLog).order_by(IngestionLog.created_at.desc()).limit(40).all() if is_admin else []
    ctx = _base_context(request, db, user, active_nav="latest")
    ctx.update({"is_admin": is_admin, "jobs": jobs, "logs": logs})
    return templates.TemplateResponse(request, "admin_ingestion.html", ctx)


@router.get("/admin/nlp", response_class=HTMLResponse)
def admin_nlp_page(request: Request, db: Session = Depends(get_db), user: User | None = Depends(get_current_user)):
    is_admin = _is_admin_user(user)
    clusters = db.query(StoryCluster).order_by(StoryCluster.last_updated_at.desc()).limit(30).all() if is_admin else []
    categories = db.query(ArticleCategory).order_by(ArticleCategory.nav_order.asc()).all()
    uncertain = []
    if is_admin:
        rows = (
            db.query(ArticleTopic, Article, Topic)
            .join(Article, ArticleTopic.article_id == Article.id)
            .join(Topic, ArticleTopic.topic_id == Topic.id)
            .filter(ArticleTopic.needs_review.is_(True))
            .limit(25)
            .all()
        )
        uncertain = [
            {
                "article_id": a.id,
                "article_title": a.title,
                "topic_id": t.id,
                "topic_name": t.name,
                "relevance_score": at.relevance_score,
            }
            for at, a, t in rows
        ]
    ctx = _base_context(request, db, user, active_nav="latest")
    ctx.update({"is_admin": is_admin, "clusters": clusters, "categories": categories, "uncertain_topics": uncertain})
    return templates.TemplateResponse(request, "admin_nlp.html", ctx)


@router.get("/settings", response_class=HTMLResponse)
def settings_page(request: Request, db: Session = Depends(get_db), user: User | None = Depends(get_current_user)):
    settings = get_settings()
    dialect = "PostgreSQL" if "postgresql" in settings.database_url else "SQLite (Local)"
    ctx = _base_context(request, db, user, active_nav="latest")
    ctx.update({"settings": settings, "db_dialect": dialect})
    return templates.TemplateResponse(request, "settings.html", ctx)
