"""Normalized relational SQLAlchemy models for CIVIC REGISTER."""

from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import (
    JSON,
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.session import Base


def utcnow() -> datetime:
    """Return current UTC naive/aware compatible timestamp."""
    return datetime.now(timezone.utc).replace(tzinfo=None)


# ---------------------------------------------------------------------------
# Users, Roles & Preferences
# ---------------------------------------------------------------------------


class Role(Base):
    __tablename__ = "roles"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(50), unique=True, nullable=False)
    description: Mapped[str] = mapped_column(String(255), default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    email: Mapped[str] = mapped_column(String(255), unique=True, nullable=False, index=True)
    full_name: Mapped[str] = mapped_column(String(120), nullable=False)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    role_id: Mapped[int] = mapped_column(ForeignKey("roles.id"), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    last_login_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)

    role: Mapped[Role] = relationship("Role")
    preferences: Mapped["UserPreference | None"] = relationship(
        "UserPreference", back_populates="user", uselist=False, cascade="all, delete-orphan"
    )


class UserPreference(Base):
    __tablename__ = "user_preferences"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), unique=True)
    default_district_id: Mapped[int | None] = mapped_column(ForeignKey("districts.id"), nullable=True)
    preferred_language: Mapped[str] = mapped_column(String(20), default="all")
    alert_frequency: Mapped[str] = mapped_column(String(30), default="immediate")
    quiet_hours_start: Mapped[str] = mapped_column(String(10), default="23:00")
    quiet_hours_end: Mapped[str] = mapped_column(String(10), default="06:00")
    browser_notifications_enabled: Mapped[bool] = mapped_column(Boolean, default=False)
    email_notifications_enabled: Mapped[bool] = mapped_column(Boolean, default=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, onupdate=utcnow)

    user: Mapped[User] = relationship("User", back_populates="preferences")


# ---------------------------------------------------------------------------
# News Sources, Permissions & Ingestion Monitoring
# ---------------------------------------------------------------------------


class NewsSource(Base):
    __tablename__ = "news_sources"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(160), unique=True, nullable=False)
    slug: Mapped[str] = mapped_column(String(120), unique=True, nullable=False, index=True)
    website: Mapped[str] = mapped_column(String(500), nullable=False)
    feed_url: Mapped[str] = mapped_column(String(1000), nullable=False)
    source_type: Mapped[str] = mapped_column(String(30), default="rss")  # rss | atom | api
    category_hint: Mapped[str] = mapped_column(String(60), default="latest")
    geo_scope: Mapped[str] = mapped_column(String(60), default="india")  # tamil_nadu | district | india | world
    district_hint: Mapped[str | None] = mapped_column(String(80), nullable=True)
    language: Mapped[str] = mapped_column(String(20), default="en")
    polling_interval_minutes: Mapped[int] = mapped_column(Integer, default=15)
    is_enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    is_official: Mapped[bool] = mapped_column(Boolean, default=False)
    source_mode: Mapped[str] = mapped_column(String(20), default="live")  # live | archive
    requires_credential: Mapped[bool] = mapped_column(Boolean, default=False)
    credential_env_var: Mapped[str | None] = mapped_column(String(80), nullable=True)
    etag: Mapped[str | None] = mapped_column(String(255), nullable=True)
    last_modified_header: Mapped[str | None] = mapped_column(String(255), nullable=True)
    last_successful_fetch: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    last_attempt_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    last_error: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)

    permission: Mapped["SourcePermission | None"] = relationship(
        "SourcePermission", back_populates="source", uselist=False, cascade="all, delete-orphan"
    )


class SourcePermission(Base):
    __tablename__ = "source_permissions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    source_id: Mapped[int] = mapped_column(ForeignKey("news_sources.id", ondelete="CASCADE"), unique=True)
    robots_respected: Mapped[bool] = mapped_column(Boolean, default=True)
    allow_full_excerpt: Mapped[bool] = mapped_column(Boolean, default=False)
    rate_limit_seconds: Mapped[int] = mapped_column(Integer, default=60)
    attribution_required: Mapped[bool] = mapped_column(Boolean, default=True)
    license_notes: Mapped[str] = mapped_column(Text, default="Public syndication feed; link back to original publisher.")
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, onupdate=utcnow)

    source: Mapped[NewsSource] = relationship("NewsSource", back_populates="permission")


class IngestionJob(Base):
    __tablename__ = "ingestion_jobs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    source_id: Mapped[int] = mapped_column(ForeignKey("news_sources.id", ondelete="CASCADE"), index=True)
    status: Mapped[str] = mapped_column(String(30), default="queued", index=True)  # queued | running | completed | failed | skipped
    trigger_type: Mapped[str] = mapped_column(String(30), default="scheduler")  # scheduler | manual | retry
    items_fetched: Mapped[int] = mapped_column(Integer, default=0)
    items_inserted: Mapped[int] = mapped_column(Integer, default=0)
    duplicates_skipped: Mapped[int] = mapped_column(Integer, default=0)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    started_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)

    source: Mapped[NewsSource] = relationship("NewsSource")


class IngestionLog(Base):
    __tablename__ = "ingestion_logs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    job_id: Mapped[int | None] = mapped_column(ForeignKey("ingestion_jobs.id", ondelete="SET NULL"), nullable=True)
    source_id: Mapped[int | None] = mapped_column(ForeignKey("news_sources.id", ondelete="SET NULL"), nullable=True)
    level: Mapped[str] = mapped_column(String(20), default="INFO")
    message: Mapped[str] = mapped_column(Text, nullable=False)
    details: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, index=True)


# ---------------------------------------------------------------------------
# Geographic Entities (All 38 Tamil Nadu Districts + Cities + Locations)
# ---------------------------------------------------------------------------


class District(Base):
    __tablename__ = "districts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    canonical_code: Mapped[str] = mapped_column(String(20), unique=True, nullable=False)
    slug: Mapped[str] = mapped_column(String(80), unique=True, nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(100), unique=True, nullable=False)
    tamil_name: Mapped[str] = mapped_column(String(120), default="")
    region_zone: Mapped[str] = mapped_column(String(60), default="Tamil Nadu")  # Northern, Southern, Western, Central, Delta
    headquarters: Mapped[str] = mapped_column(String(100), nullable=False)
    latitude: Mapped[float] = mapped_column(Float, nullable=False)
    longitude: Mapped[float] = mapped_column(Float, nullable=False)
    aliases: Mapped[list] = mapped_column(JSON, default=list)


class City(Base):
    __tablename__ = "cities"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    district_id: Mapped[int] = mapped_column(ForeignKey("districts.id", ondelete="CASCADE"), index=True)
    slug: Mapped[str] = mapped_column(String(100), unique=True, nullable=False)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    latitude: Mapped[float] = mapped_column(Float, nullable=False)
    longitude: Mapped[float] = mapped_column(Float, nullable=False)
    is_headquarters: Mapped[bool] = mapped_column(Boolean, default=False)
    aliases: Mapped[list] = mapped_column(JSON, default=list)

    district: Mapped[District] = relationship("District")


class Location(Base):
    __tablename__ = "locations"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(140), nullable=False, index=True)
    slug: Mapped[str] = mapped_column(String(140), unique=True, nullable=False)
    location_type: Mapped[str] = mapped_column(String(40), default="district")  # city | district | state | country | international | unknown
    state_name: Mapped[str | None] = mapped_column(String(100), nullable=True)
    country_name: Mapped[str | None] = mapped_column(String(100), nullable=True)
    district_id: Mapped[int | None] = mapped_column(ForeignKey("districts.id"), nullable=True)
    city_id: Mapped[int | None] = mapped_column(ForeignKey("cities.id"), nullable=True)
    latitude: Mapped[float | None] = mapped_column(Float, nullable=True)
    longitude: Mapped[float | None] = mapped_column(Float, nullable=True)


# ---------------------------------------------------------------------------
# Categories, Languages & Articles
# ---------------------------------------------------------------------------


class ArticleCategory(Base):
    __tablename__ = "article_categories"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    slug: Mapped[str] = mapped_column(String(60), unique=True, nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(80), unique=True, nullable=False)
    description: Mapped[str] = mapped_column(String(255), default="")
    nav_order: Mapped[int] = mapped_column(Integer, default=100)


class ArticleLanguage(Base):
    __tablename__ = "article_languages"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    code: Mapped[str] = mapped_column(String(16), unique=True, nullable=False)
    name: Mapped[str] = mapped_column(String(60), nullable=False)


class Article(Base):
    __tablename__ = "articles"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    source_id: Mapped[int] = mapped_column(ForeignKey("news_sources.id", ondelete="CASCADE"), index=True)
    category_id: Mapped[int | None] = mapped_column(ForeignKey("article_categories.id"), nullable=True, index=True)
    language_id: Mapped[int | None] = mapped_column(ForeignKey("article_languages.id"), nullable=True)
    canonical_url: Mapped[str] = mapped_column(String(1000), unique=True, nullable=False)
    title: Mapped[str] = mapped_column(String(500), nullable=False)
    normalized_title: Mapped[str] = mapped_column(String(500), nullable=False, index=True)
    title_hash: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    subtitle: Mapped[str | None] = mapped_column(String(500), nullable=True)
    summary_excerpt: Mapped[str] = mapped_column(Text, default="")
    publisher_name: Mapped[str] = mapped_column(String(160), nullable=False)
    author: Mapped[str | None] = mapped_column(String(160), nullable=True)
    image_url: Mapped[str | None] = mapped_column(String(1000), nullable=True)
    geo_scope: Mapped[str] = mapped_column(String(40), default="india", index=True)  # tamil_nadu | india | world
    event_status: Mapped[str] = mapped_column(String(30), default="newly_published", index=True)  # newly_published | developing | breaking | updated | archived
    is_breaking_candidate: Mapped[bool] = mapped_column(Boolean, default=False)
    is_official_source: Mapped[bool] = mapped_column(Boolean, default=False)
    record_origin: Mapped[str] = mapped_column(String(20), default="live", index=True)  # live | archive
    published_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, index=True)
    ingested_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, index=True)
    last_verified_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, onupdate=utcnow)

    source: Mapped[NewsSource] = relationship("NewsSource")
    category: Mapped[ArticleCategory | None] = relationship("ArticleCategory")
    language: Mapped[ArticleLanguage | None] = relationship("ArticleLanguage")
    content: Mapped["ArticleContent | None"] = relationship(
        "ArticleContent", back_populates="article", uselist=False, cascade="all, delete-orphan"
    )
    location_links: Mapped[list["ArticleLocation"]] = relationship(
        "ArticleLocation", back_populates="article", cascade="all, delete-orphan"
    )
    keywords: Mapped[list["ExtractedKeyword"]] = relationship(
        "ExtractedKeyword", back_populates="article", cascade="all, delete-orphan"
    )
    sentiment: Mapped["SentimentResult | None"] = relationship(
        "SentimentResult", back_populates="article", uselist=False, cascade="all, delete-orphan"
    )

    __table_args__ = (
        Index("ix_articles_scope_published", "geo_scope", "published_at"),
        Index("ix_articles_origin_published", "record_origin", "published_at"),
    )


class ArticleContent(Base):
    __tablename__ = "article_content"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    article_id: Mapped[int] = mapped_column(ForeignKey("articles.id", ondelete="CASCADE"), unique=True)
    raw_text: Mapped[str] = mapped_column(Text, default="")
    cleaned_text: Mapped[str] = mapped_column(Text, default="")
    word_count: Mapped[int] = mapped_column(Integer, default=0)
    nlp_processed: Mapped[bool] = mapped_column(Boolean, default=False, index=True)
    processed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)

    article: Mapped[Article] = relationship("Article", back_populates="content")


class ArticleLocation(Base):
    __tablename__ = "article_locations"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    article_id: Mapped[int] = mapped_column(ForeignKey("articles.id", ondelete="CASCADE"), index=True)
    location_id: Mapped[int] = mapped_column(ForeignKey("locations.id", ondelete="CASCADE"), index=True)
    district_id: Mapped[int | None] = mapped_column(ForeignKey("districts.id"), nullable=True, index=True)
    city_id: Mapped[int | None] = mapped_column(ForeignKey("cities.id"), nullable=True)
    precision_level: Mapped[str] = mapped_column(String(30), default="unknown")  # confirmed | inferred_district | state_level | unknown
    confidence: Mapped[float] = mapped_column(Float, default=0.0)
    matched_term: Mapped[str | None] = mapped_column(String(120), nullable=True)
    is_primary: Mapped[bool] = mapped_column(Boolean, default=True)

    article: Mapped[Article] = relationship("Article", back_populates="location_links")
    location: Mapped[Location] = relationship("Location")
    district: Mapped[District | None] = relationship("District")
    city: Mapped[City | None] = relationship("City")


# ---------------------------------------------------------------------------
# NLP Topics, Story Clusters, Entities, Keywords & Trends
# ---------------------------------------------------------------------------


class Topic(Base):
    __tablename__ = "topics"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    slug: Mapped[str] = mapped_column(String(120), unique=True, nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    top_terms: Mapped[list] = mapped_column(JSON, default=list)
    model_name: Mapped[str] = mapped_column(String(80), default="tfidf-nmf")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, onupdate=utcnow)


class ArticleTopic(Base):
    __tablename__ = "article_topics"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    article_id: Mapped[int] = mapped_column(ForeignKey("articles.id", ondelete="CASCADE"), index=True)
    topic_id: Mapped[int] = mapped_column(ForeignKey("topics.id", ondelete="CASCADE"), index=True)
    relevance_score: Mapped[float] = mapped_column(Float, default=0.0)
    needs_review: Mapped[bool] = mapped_column(Boolean, default=False)

    __table_args__ = (UniqueConstraint("article_id", "topic_id", name="uq_article_topic"),)


class StoryCluster(Base):
    __tablename__ = "story_clusters"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    cluster_key: Mapped[str] = mapped_column(String(100), unique=True, nullable=False, index=True)
    headline: Mapped[str] = mapped_column(String(500), nullable=False)
    summary: Mapped[str] = mapped_column(Text, default="")
    primary_category: Mapped[str] = mapped_column(String(60), default="latest")
    geo_scope: Mapped[str] = mapped_column(String(40), default="india")
    primary_district_id: Mapped[int | None] = mapped_column(ForeignKey("districts.id"), nullable=True)
    event_status: Mapped[str] = mapped_column(String(30), default="newly_published", index=True)
    verification_status: Mapped[str] = mapped_column(String(60), default="Single-source report")
    source_count: Mapped[int] = mapped_column(Integer, default=1)
    article_count: Mapped[int] = mapped_column(Integer, default=1)
    needs_review: Mapped[bool] = mapped_column(Boolean, default=False)
    first_reported_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, index=True)
    last_updated_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class ClusterArticle(Base):
    __tablename__ = "cluster_articles"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    cluster_id: Mapped[int] = mapped_column(ForeignKey("story_clusters.id", ondelete="CASCADE"), index=True)
    article_id: Mapped[int] = mapped_column(ForeignKey("articles.id", ondelete="CASCADE"), unique=True)
    similarity_score: Mapped[float] = mapped_column(Float, default=1.0)
    added_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class ExtractedKeyword(Base):
    __tablename__ = "extracted_keywords"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    article_id: Mapped[int] = mapped_column(ForeignKey("articles.id", ondelete="CASCADE"), index=True)
    keyword: Mapped[str] = mapped_column(String(120), nullable=False, index=True)
    tfidf_score: Mapped[float] = mapped_column(Float, default=0.0)
    frequency: Mapped[int] = mapped_column(Integer, default=1)

    article: Mapped[Article] = relationship("Article", back_populates="keywords")


class NamedEntity(Base):
    __tablename__ = "named_entities"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    normalized_name: Mapped[str] = mapped_column(String(200), nullable=False, index=True)
    entity_type: Mapped[str] = mapped_column(String(50), nullable=False, index=True)  # PERSON | ORG | GOVT_DEPT | CITY | DISTRICT | LOCATION | DATE | EVENT

    __table_args__ = (UniqueConstraint("normalized_name", "entity_type", name="uq_entity_norm_type"),)


class ArticleEntity(Base):
    __tablename__ = "article_entities"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    article_id: Mapped[int] = mapped_column(ForeignKey("articles.id", ondelete="CASCADE"), index=True)
    entity_id: Mapped[int] = mapped_column(ForeignKey("named_entities.id", ondelete="CASCADE"), index=True)
    mentions: Mapped[int] = mapped_column(Integer, default=1)

    __table_args__ = (UniqueConstraint("article_id", "entity_id", name="uq_article_entity"),)


class SentimentResult(Base):
    __tablename__ = "sentiment_results"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    article_id: Mapped[int] = mapped_column(ForeignKey("articles.id", ondelete="CASCADE"), unique=True)
    label: Mapped[str] = mapped_column(String(20), default="Neutral")  # Positive | Negative | Neutral
    confidence: Mapped[float] = mapped_column(Float, default=0.5)
    polarity_score: Mapped[float] = mapped_column(Float, default=0.0)
    model_version: Mapped[str] = mapped_column(String(60), default="lexicon-tfidf-v1")
    computed_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)

    article: Mapped[Article] = relationship("Article", back_populates="sentiment")


class TrendSnapshot(Base):
    __tablename__ = "trend_snapshots"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    window_label: Mapped[str] = mapped_column(String(20), nullable=False, index=True)  # 15m | 1h | 6h | 24h | 7d | 30d
    geo_filter: Mapped[str] = mapped_column(String(60), default="all", index=True)
    topic_term: Mapped[str] = mapped_column(String(160), nullable=False)
    article_count: Mapped[int] = mapped_column(Integer, default=0)
    previous_count: Mapped[int] = mapped_column(Integer, default=0)
    growth_rate: Mapped[float] = mapped_column(Float, default=0.0)
    geographic_spread: Mapped[int] = mapped_column(Integer, default=0)
    publisher_count: Mapped[int] = mapped_column(Integer, default=0)
    is_emerging: Mapped[bool] = mapped_column(Boolean, default=False)
    methodology_note: Mapped[str] = mapped_column(String(255), default="Window count vs prior baseline window")
    computed_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, index=True)


# ---------------------------------------------------------------------------
# Summaries, Source Comparisons, Alerts, Saved Articles & Audit Logs
# ---------------------------------------------------------------------------


class ArticleSummary(Base):
    __tablename__ = "article_summaries"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    article_id: Mapped[int | None] = mapped_column(ForeignKey("articles.id", ondelete="CASCADE"), nullable=True, index=True)
    cluster_id: Mapped[int | None] = mapped_column(ForeignKey("story_clusters.id", ondelete="CASCADE"), nullable=True, index=True)
    summary_text: Mapped[str] = mapped_column(Text, nullable=False)
    source_citations: Mapped[list] = mapped_column(JSON, default=list)
    is_ai_generated: Mapped[bool] = mapped_column(Boolean, default=True)
    generated_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class ArticleTranslation(Base):
    __tablename__ = "article_translations"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    article_id: Mapped[int] = mapped_column(ForeignKey("articles.id", ondelete="CASCADE"), index=True)
    target_lang: Mapped[str] = mapped_column(String(16), nullable=False)
    translated_title: Mapped[str] = mapped_column(String(600), nullable=False)
    translated_excerpt: Mapped[str] = mapped_column(Text, default="")
    provider: Mapped[str] = mapped_column(String(60), default="google-gtx")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)

    __table_args__ = (UniqueConstraint("article_id", "target_lang", name="uq_article_translation"),)


class SourceComparison(Base):
    __tablename__ = "source_comparisons"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    cluster_id: Mapped[int] = mapped_column(ForeignKey("story_clusters.id", ondelete="CASCADE"), unique=True)
    common_facts: Mapped[list] = mapped_column(JSON, default=list)
    differing_details: Mapped[list] = mapped_column(JSON, default=list)
    verification_status: Mapped[str] = mapped_column(String(60), default="Single-source report")
    evidence_rule: Mapped[str] = mapped_column(String(255), default="")
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, onupdate=utcnow)


class UserSubscription(Base):
    __tablename__ = "user_subscriptions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    subscription_type: Mapped[str] = mapped_column(String(40), nullable=False)  # district | city | topic | keyword | category | developing_story
    target_value: Mapped[str] = mapped_column(String(160), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)

    __table_args__ = (UniqueConstraint("user_id", "subscription_type", "target_value", name="uq_user_sub"),)


class Notification(Base):
    __tablename__ = "notifications"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    cluster_id: Mapped[int | None] = mapped_column(ForeignKey("story_clusters.id", ondelete="SET NULL"), nullable=True)
    article_id: Mapped[int | None] = mapped_column(ForeignKey("articles.id", ondelete="SET NULL"), nullable=True)
    title: Mapped[str] = mapped_column(String(300), nullable=False)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    channel: Mapped[str] = mapped_column(String(30), default="in_app")
    is_read: Mapped[bool] = mapped_column(Boolean, default=False, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, index=True)

    __table_args__ = (UniqueConstraint("user_id", "cluster_id", "channel", name="uq_user_cluster_notif"),)


class SavedArticle(Base):
    __tablename__ = "saved_articles"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    article_id: Mapped[int] = mapped_column(ForeignKey("articles.id", ondelete="CASCADE"), index=True)
    note: Mapped[str] = mapped_column(Text, default="")
    saved_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)

    __table_args__ = (UniqueConstraint("user_id", "article_id", name="uq_saved_article"),)


class AuditLog(Base):
    __tablename__ = "audit_logs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    actor_user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    actor_email: Mapped[str] = mapped_column(String(255), default="system")
    action: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    target_type: Mapped[str] = mapped_column(String(60), nullable=False)
    target_id: Mapped[str] = mapped_column(String(80), default="")
    details: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, index=True)
