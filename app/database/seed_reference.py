"""Idempotent reference data seeding for roles, categories, TN districts, and permitted RSS sources."""

from __future__ import annotations

import bcrypt
from sqlalchemy.orm import Session

from app.config import get_settings
from app.database.models import (
    ArticleCategory,
    ArticleLanguage,
    City,
    District,
    Location,
    NewsSource,
    Role,
    SourcePermission,
    User,
    UserPreference,
)
from app.database.tamil_nadu_data import GLOBAL_HUBS, INDIAN_CITIES, TAMIL_NADU_DISTRICTS

CATEGORIES = [
    ("latest", "Latest", "All recent verified dispatches", 1),
    ("tamil-nadu", "Tamil Nadu", "Statewide Tamil Nadu governance, civic, and regional coverage", 2),
    ("india", "India", "National policy, parliament, economy, and union affairs", 3),
    ("world", "World", "International diplomacy, global economy, and world events", 4),
    ("politics", "Politics", "Legislative affairs, elections, and public policy", 5),
    ("business", "Business", "Markets, industry, trade, and economic indicators", 6),
    ("education", "Education", "Schools, universities, examinations, and research policy", 7),
    ("weather", "Weather", "Monsoon, IMD bulletins, reservoirs, and climate conditions", 8),
    ("sports", "Sports", "National and international sporting developments", 9),
    ("technology", "Technology", "Science, space, digital infrastructure, and computing", 10),
    ("transport", "Transport", "Railways, highways, aviation, and public transit", 11),
    ("infrastructure", "Infrastructure", "Public works, energy, ports, and urban utilities", 12),
    ("public-safety", "Public Safety", "Emergency advisories, civic safety, and disaster response", 13),
    ("environment", "Environment", "Ecology, water resources, conservation, and air quality", 14),
]

LANGUAGES = [
    ("en", "English"),
    ("ta", "Tamil"),
    ("hi", "Hindi"),
]

# Real, publicly accessible RSS/Atom syndication feeds (no paywall scraping)
DEFAULT_NEWS_SOURCES = [
    {
        "name": "The Hindu — Tamil Nadu",
        "slug": "the-hindu-tamil-nadu",
        "website": "https://www.thehindu.com/news/national/tamil-nadu/",
        "feed_url": "https://www.thehindu.com/news/national/tamil-nadu/feeder/default.rss",
        "source_type": "rss",
        "category_hint": "tamil-nadu",
        "geo_scope": "tamil_nadu",
        "language": "en",
        "polling_interval_minutes": 15,
        "is_official": False,
        "license_notes": "Public RSS feed; headline, summary excerpt, and canonical link attribution.",
    },
    {
        "name": "The Hindu — Chennai",
        "slug": "the-hindu-chennai",
        "website": "https://www.thehindu.com/news/cities/chennai/",
        "feed_url": "https://www.thehindu.com/news/cities/chennai/feeder/default.rss",
        "source_type": "rss",
        "category_hint": "tamil-nadu",
        "geo_scope": "tamil_nadu",
        "district_hint": "chennai",
        "language": "en",
        "polling_interval_minutes": 15,
        "is_official": False,
        "license_notes": "Public RSS feed for Chennai regional dispatches.",
    },
    {
        "name": "The Hindu — Coimbatore",
        "slug": "the-hindu-coimbatore",
        "website": "https://www.thehindu.com/news/cities/Coimbatore/",
        "feed_url": "https://www.thehindu.com/news/cities/Coimbatore/feeder/default.rss",
        "source_type": "rss",
        "category_hint": "tamil-nadu",
        "geo_scope": "tamil_nadu",
        "district_hint": "coimbatore",
        "language": "en",
        "polling_interval_minutes": 20,
        "is_official": False,
        "license_notes": "Public RSS feed for Coimbatore regional dispatches.",
    },
    {
        "name": "The Hindu — Madurai",
        "slug": "the-hindu-madurai",
        "website": "https://www.thehindu.com/news/cities/Madurai/",
        "feed_url": "https://www.thehindu.com/news/cities/Madurai/feeder/default.rss",
        "source_type": "rss",
        "category_hint": "tamil-nadu",
        "geo_scope": "tamil_nadu",
        "district_hint": "madurai",
        "language": "en",
        "polling_interval_minutes": 20,
        "is_official": False,
        "license_notes": "Public RSS feed for Madurai regional dispatches.",
    },
    {
        "name": "The Hindu — Tiruchirapalli",
        "slug": "the-hindu-trichy",
        "website": "https://www.thehindu.com/news/cities/Tiruchirapalli/",
        "feed_url": "https://www.thehindu.com/news/cities/Tiruchirapalli/feeder/default.rss",
        "source_type": "rss",
        "category_hint": "tamil-nadu",
        "geo_scope": "tamil_nadu",
        "district_hint": "tiruchirappalli",
        "language": "en",
        "polling_interval_minutes": 20,
        "is_official": False,
        "license_notes": "Public RSS feed for Tiruchirappalli regional dispatches.",
    },
    {
        "name": "Press Information Bureau (India)",
        "slug": "pib-india",
        "website": "https://pib.gov.in/",
        "feed_url": "https://pib.gov.in/RssMain.aspx?ModId=6&Lang=1&Regid=3",
        "source_type": "rss",
        "category_hint": "politics",
        "geo_scope": "india",
        "language": "en",
        "polling_interval_minutes": 15,
        "is_official": True,
        "license_notes": "Official Government of India Press Information Bureau public RSS feed.",
    },
    {
        "name": "The Hindu — National",
        "slug": "the-hindu-national",
        "website": "https://www.thehindu.com/news/national/",
        "feed_url": "https://www.thehindu.com/news/national/feeder/default.rss",
        "source_type": "rss",
        "category_hint": "india",
        "geo_scope": "india",
        "language": "en",
        "polling_interval_minutes": 15,
        "is_official": False,
        "license_notes": "Public RSS feed for Indian national coverage.",
    },
    {
        "name": "BBC News — India",
        "slug": "bbc-india",
        "website": "https://www.bbc.com/news/world/asia/india",
        "feed_url": "https://feeds.bbci.co.uk/news/world/asia/india/rss.xml",
        "source_type": "rss",
        "category_hint": "india",
        "geo_scope": "india",
        "language": "en",
        "polling_interval_minutes": 20,
        "is_official": False,
        "license_notes": "Public BBC News India syndication RSS feed.",
    },
    {
        "name": "BBC News — World",
        "slug": "bbc-world",
        "website": "https://www.bbc.com/news/world",
        "feed_url": "https://feeds.bbci.co.uk/news/world/rss.xml",
        "source_type": "rss",
        "category_hint": "world",
        "geo_scope": "world",
        "language": "en",
        "polling_interval_minutes": 15,
        "is_official": False,
        "license_notes": "Public BBC News World syndication RSS feed.",
    },
    {
        "name": "The Hindu — Business",
        "slug": "the-hindu-business",
        "website": "https://www.thehindu.com/business/",
        "feed_url": "https://www.thehindu.com/business/feeder/default.rss",
        "source_type": "rss",
        "category_hint": "business",
        "geo_scope": "india",
        "language": "en",
        "polling_interval_minutes": 20,
        "is_official": False,
        "license_notes": "Public RSS feed for business and economy news.",
    },
    {
        "name": "The Hindu — Education",
        "slug": "the-hindu-education",
        "website": "https://www.thehindu.com/education/",
        "feed_url": "https://www.thehindu.com/education/feeder/default.rss",
        "source_type": "rss",
        "category_hint": "education",
        "geo_scope": "india",
        "language": "en",
        "polling_interval_minutes": 30,
        "is_official": False,
        "license_notes": "Public RSS feed for education coverage.",
    },
    {
        "name": "The Hindu — Sport",
        "slug": "the-hindu-sport",
        "website": "https://www.thehindu.com/sport/",
        "feed_url": "https://www.thehindu.com/sport/feeder/default.rss",
        "source_type": "rss",
        "category_hint": "sports",
        "geo_scope": "india",
        "language": "en",
        "polling_interval_minutes": 20,
        "is_official": False,
        "license_notes": "Public RSS feed for sports coverage.",
    },
    {
        "name": "The Hindu — Sci-Tech",
        "slug": "the-hindu-scitech",
        "website": "https://www.thehindu.com/sci-tech/",
        "feed_url": "https://www.thehindu.com/sci-tech/feeder/default.rss",
        "source_type": "rss",
        "category_hint": "technology",
        "geo_scope": "india",
        "language": "en",
        "polling_interval_minutes": 30,
        "is_official": False,
        "license_notes": "Public RSS feed for science, technology, and environment.",
    },
    {
        "name": "BBC Tamil",
        "slug": "bbc-tamil",
        "website": "https://www.bbc.com/tamil",
        "feed_url": "https://feeds.bbci.co.uk/tamil/rss.xml",
        "source_type": "rss",
        "category_hint": "tamil-nadu",
        "geo_scope": "tamil_nadu",
        "language": "ta",
        "polling_interval_minutes": 20,
        "is_official": False,
        "license_notes": "Public BBC Tamil RSS feed supporting Tamil-script NLP verification.",
    },
    {
        "name": "News18 Tamil — Tamil Nadu",
        "slug": "news18-tamil-tn",
        "website": "https://tamil.news18.com/tamil-nadu/",
        "feed_url": "https://tamil.news18.com/commonfeeds/v1/tam/rss/tamil-nadu.xml",
        "source_type": "rss",
        "category_hint": "tamil-nadu",
        "geo_scope": "tamil_nadu",
        "language": "ta",
        "polling_interval_minutes": 15,
        "is_official": False,
        "license_notes": "Public News18 Tamil Nadu regional RSS feed.",
    },
    {
        "name": "Oneindia Tamil — News",
        "slug": "oneindia-tamil",
        "website": "https://tamil.oneindia.com/",
        "feed_url": "https://tamil.oneindia.com/rss/feeds/tamil-news-fb.xml",
        "source_type": "rss",
        "category_hint": "tamil-nadu",
        "geo_scope": "tamil_nadu",
        "language": "ta",
        "polling_interval_minutes": 20,
        "is_official": False,
        "license_notes": "Public Oneindia Tamil RSS feed.",
    },
    {
        "name": "NewsAPI (Credential Required)",
        "slug": "newsapi-external",
        "website": "https://newsapi.org/",
        "feed_url": "https://newsapi.org/v2/top-headlines?country=in",
        "source_type": "api",
        "category_hint": "india",
        "geo_scope": "india",
        "language": "en",
        "polling_interval_minutes": 30,
        "is_enabled": False,
        "requires_credential": True,
        "credential_env_var": "NEWSAPI_KEY",
        "license_notes": "Requires NEWSAPI_KEY in .env; remains disabled until configured.",
    },
]


def seed_reference_data(db: Session) -> None:
    """Populate roles, categories, languages, 38 TN districts, cities, and default sources."""
    # Roles
    for role_name, desc in [
        ("admin", "Editorial & system administrator"),
        ("editor", "Newsroom analyst and cluster curator"),
        ("reader", "Registered reader with saved articles and alerts"),
    ]:
        if not db.query(Role).filter_by(name=role_name).first():
            db.add(Role(name=role_name, description=desc))
    db.flush()

    # Languages
    for code, name in LANGUAGES:
        if not db.query(ArticleLanguage).filter_by(code=code).first():
            db.add(ArticleLanguage(code=code, name=name))

    # Categories
    for slug, name, desc, order in CATEGORIES:
        if not db.query(ArticleCategory).filter_by(slug=slug).first():
            db.add(ArticleCategory(slug=slug, name=name, description=desc, nav_order=order))

    # 38 Tamil Nadu Districts & Cities
    for dist_data in TAMIL_NADU_DISTRICTS:
        district = db.query(District).filter_by(slug=dist_data["slug"]).first()
        if not district:
            district = District(
                canonical_code=dist_data["canonical_code"],
                slug=dist_data["slug"],
                name=dist_data["name"],
                tamil_name=dist_data["tamil_name"],
                region_zone=dist_data["region_zone"],
                headquarters=dist_data["headquarters"],
                latitude=dist_data["latitude"],
                longitude=dist_data["longitude"],
                aliases=dist_data["aliases"],
            )
            db.add(district)
            db.flush()

        # District-level location record
        dist_loc_slug = f"district-{district.slug}"
        if not db.query(Location).filter_by(slug=dist_loc_slug).first():
            db.add(
                Location(
                    name=district.name,
                    slug=dist_loc_slug,
                    location_type="district",
                    state_name="Tamil Nadu",
                    country_name="India",
                    district_id=district.id,
                    latitude=district.latitude,
                    longitude=district.longitude,
                )
            )

        for city_name, lat, lon, is_hq in dist_data["cities"]:
            city_slug = f"{district.slug}-{city_name.lower().replace(' ', '-').replace('.', '')}"
            city = db.query(City).filter_by(slug=city_slug).first()
            if not city:
                city = City(
                    district_id=district.id,
                    slug=city_slug,
                    name=city_name,
                    latitude=lat,
                    longitude=lon,
                    is_headquarters=is_hq,
                    aliases=[city_name],
                )
                db.add(city)
                db.flush()

            city_loc_slug = f"city-{city_slug}"
            if not db.query(Location).filter_by(slug=city_loc_slug).first():
                db.add(
                    Location(
                        name=city_name,
                        slug=city_loc_slug,
                        location_type="city",
                        state_name="Tamil Nadu",
                        country_name="India",
                        district_id=district.id,
                        city_id=city.id,
                        latitude=lat,
                        longitude=lon,
                    )
                )

    # State, National, Global fallback location records
    if not db.query(Location).filter_by(slug="state-tamil-nadu").first():
        db.add(
            Location(
                name="Tamil Nadu",
                slug="state-tamil-nadu",
                location_type="state",
                state_name="Tamil Nadu",
                country_name="India",
                latitude=11.1271,
                longitude=78.6569,
            )
        )

    for city_name, lat, lon, state in INDIAN_CITIES:
        slug = f"india-{city_name.lower().replace(' ', '-')}"
        if not db.query(Location).filter_by(slug=slug).first():
            db.add(
                Location(
                    name=city_name,
                    slug=slug,
                    location_type="city",
                    state_name=state,
                    country_name="India",
                    latitude=lat,
                    longitude=lon,
                )
            )

    for place_name, lat, lon, country in GLOBAL_HUBS:
        slug = f"world-{place_name.lower().replace(' ', '-')}"
        if not db.query(Location).filter_by(slug=slug).first():
            db.add(
                Location(
                    name=place_name,
                    slug=slug,
                    location_type="international",
                    country_name=country,
                    latitude=lat,
                    longitude=lon,
                )
            )

    # Default Admin & Reader Accounts
    settings = get_settings()
    admin_role = db.query(Role).filter_by(name="admin").one()
    reader_role = db.query(Role).filter_by(name="reader").one()
    tirunelveli = db.query(District).filter_by(slug="tirunelveli").first()

    if not db.query(User).filter_by(email=settings.admin_email).first():
        pw_hash = bcrypt.hashpw(settings.admin_password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")
        admin_user = User(
            email=settings.admin_email,
            full_name="Managing Editor",
            password_hash=pw_hash,
            role_id=admin_role.id,
        )
        db.add(admin_user)
        db.flush()
        db.add(UserPreference(user_id=admin_user.id, default_district_id=tirunelveli.id if tirunelveli else None))

    reader_email = "reader@civicregister.local"
    if not db.query(User).filter_by(email=reader_email).first():
        pw_hash = bcrypt.hashpw(b"ReaderPass123!", bcrypt.gensalt()).decode("utf-8")
        reader_user = User(
            email=reader_email,
            full_name="Subramanian R.",
            password_hash=pw_hash,
            role_id=reader_role.id,
        )
        db.add(reader_user)
        db.flush()
        db.add(UserPreference(user_id=reader_user.id, default_district_id=tirunelveli.id if tirunelveli else None))

    # News Sources
    for src_data in DEFAULT_NEWS_SOURCES:
        if not db.query(NewsSource).filter_by(slug=src_data["slug"]).first():
            license_notes = src_data["license_notes"]
            src_fields = {k: v for k, v in src_data.items() if k != "license_notes"}
            src = NewsSource(**src_fields)
            db.add(src)
            db.flush()
            db.add(
                SourcePermission(
                    source_id=src.id,
                    robots_respected=True,
                    allow_full_excerpt=False,
                    rate_limit_seconds=60,
                    attribution_required=True,
                    license_notes=license_notes,
                )
            )

    db.commit()
