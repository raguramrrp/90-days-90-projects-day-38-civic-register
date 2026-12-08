-- CIVIC REGISTER PostgreSQL Schema Reference (30 normalized relational tables)
-- Mirrors SQLAlchemy models in app/database/models.py and Alembic migrations.

CREATE TABLE IF NOT EXISTS roles (
    id SERIAL PRIMARY KEY,
    name VARCHAR(50) NOT NULL UNIQUE,
    description VARCHAR(255) NOT NULL DEFAULT '',
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS users (
    id SERIAL PRIMARY KEY,
    email VARCHAR(255) NOT NULL UNIQUE,
    full_name VARCHAR(120) NOT NULL,
    password_hash VARCHAR(255) NOT NULL,
    role_id INTEGER NOT NULL REFERENCES roles(id),
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    last_login_at TIMESTAMP
);

CREATE TABLE IF NOT EXISTS districts (
    id SERIAL PRIMARY KEY,
    canonical_code VARCHAR(20) NOT NULL UNIQUE,
    slug VARCHAR(80) NOT NULL UNIQUE,
    name VARCHAR(100) NOT NULL UNIQUE,
    tamil_name VARCHAR(120) NOT NULL DEFAULT '',
    region_zone VARCHAR(60) NOT NULL DEFAULT 'Tamil Nadu',
    headquarters VARCHAR(100) NOT NULL,
    latitude DOUBLE PRECISION NOT NULL,
    longitude DOUBLE PRECISION NOT NULL,
    aliases JSONB NOT NULL DEFAULT '[]'::jsonb
);

CREATE TABLE IF NOT EXISTS cities (
    id SERIAL PRIMARY KEY,
    district_id INTEGER NOT NULL REFERENCES districts(id) ON DELETE CASCADE,
    slug VARCHAR(100) NOT NULL UNIQUE,
    name VARCHAR(120) NOT NULL,
    latitude DOUBLE PRECISION NOT NULL,
    longitude DOUBLE PRECISION NOT NULL,
    is_headquarters BOOLEAN NOT NULL DEFAULT FALSE,
    aliases JSONB NOT NULL DEFAULT '[]'::jsonb
);

CREATE TABLE IF NOT EXISTS locations (
    id SERIAL PRIMARY KEY,
    name VARCHAR(140) NOT NULL,
    slug VARCHAR(140) NOT NULL UNIQUE,
    location_type VARCHAR(40) NOT NULL DEFAULT 'district',
    state_name VARCHAR(100),
    country_name VARCHAR(100),
    district_id INTEGER REFERENCES districts(id),
    city_id INTEGER REFERENCES cities(id),
    latitude DOUBLE PRECISION,
    longitude DOUBLE PRECISION
);

CREATE TABLE IF NOT EXISTS user_preferences (
    id SERIAL PRIMARY KEY,
    user_id INTEGER NOT NULL UNIQUE REFERENCES users(id) ON DELETE CASCADE,
    default_district_id INTEGER REFERENCES districts(id),
    preferred_language VARCHAR(20) NOT NULL DEFAULT 'all',
    alert_frequency VARCHAR(30) NOT NULL DEFAULT 'immediate',
    quiet_hours_start VARCHAR(10) NOT NULL DEFAULT '23:00',
    quiet_hours_end VARCHAR(10) NOT NULL DEFAULT '06:00',
    browser_notifications_enabled BOOLEAN NOT NULL DEFAULT FALSE,
    email_notifications_enabled BOOLEAN NOT NULL DEFAULT FALSE,
    updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS news_sources (
    id SERIAL PRIMARY KEY,
    name VARCHAR(160) NOT NULL UNIQUE,
    slug VARCHAR(120) NOT NULL UNIQUE,
    website VARCHAR(500) NOT NULL,
    feed_url VARCHAR(1000) NOT NULL,
    source_type VARCHAR(30) NOT NULL DEFAULT 'rss',
    category_hint VARCHAR(60) NOT NULL DEFAULT 'latest',
    geo_scope VARCHAR(60) NOT NULL DEFAULT 'india',
    district_hint VARCHAR(80),
    language VARCHAR(20) NOT NULL DEFAULT 'en',
    polling_interval_minutes INTEGER NOT NULL DEFAULT 15,
    is_enabled BOOLEAN NOT NULL DEFAULT TRUE,
    is_official BOOLEAN NOT NULL DEFAULT FALSE,
    source_mode VARCHAR(20) NOT NULL DEFAULT 'live',
    requires_credential BOOLEAN NOT NULL DEFAULT FALSE,
    credential_env_var VARCHAR(80),
    etag VARCHAR(255),
    last_modified_header VARCHAR(255),
    last_successful_fetch TIMESTAMP,
    last_attempt_at TIMESTAMP,
    last_error TEXT,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS source_permissions (
    id SERIAL PRIMARY KEY,
    source_id INTEGER NOT NULL UNIQUE REFERENCES news_sources(id) ON DELETE CASCADE,
    robots_respected BOOLEAN NOT NULL DEFAULT TRUE,
    allow_full_excerpt BOOLEAN NOT NULL DEFAULT FALSE,
    rate_limit_seconds INTEGER NOT NULL DEFAULT 60,
    attribution_required BOOLEAN NOT NULL DEFAULT TRUE,
    license_notes TEXT NOT NULL,
    updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS ingestion_jobs (
    id SERIAL PRIMARY KEY,
    source_id INTEGER NOT NULL REFERENCES news_sources(id) ON DELETE CASCADE,
    status VARCHAR(30) NOT NULL DEFAULT 'queued',
    trigger_type VARCHAR(30) NOT NULL DEFAULT 'scheduler',
    items_fetched INTEGER NOT NULL DEFAULT 0,
    items_inserted INTEGER NOT NULL DEFAULT 0,
    duplicates_skipped INTEGER NOT NULL DEFAULT 0,
    error_message TEXT,
    started_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    finished_at TIMESTAMP
);

CREATE TABLE IF NOT EXISTS ingestion_logs (
    id SERIAL PRIMARY KEY,
    job_id INTEGER REFERENCES ingestion_jobs(id) ON DELETE SET NULL,
    source_id INTEGER REFERENCES news_sources(id) ON DELETE SET NULL,
    level VARCHAR(20) NOT NULL DEFAULT 'INFO',
    message TEXT NOT NULL,
    details JSONB,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS article_categories (
    id SERIAL PRIMARY KEY,
    slug VARCHAR(60) NOT NULL UNIQUE,
    name VARCHAR(80) NOT NULL UNIQUE,
    description VARCHAR(255) NOT NULL DEFAULT '',
    nav_order INTEGER NOT NULL DEFAULT 100
);

CREATE TABLE IF NOT EXISTS article_languages (
    id SERIAL PRIMARY KEY,
    code VARCHAR(16) NOT NULL UNIQUE,
    name VARCHAR(60) NOT NULL
);

CREATE TABLE IF NOT EXISTS articles (
    id SERIAL PRIMARY KEY,
    source_id INTEGER NOT NULL REFERENCES news_sources(id) ON DELETE CASCADE,
    category_id INTEGER REFERENCES article_categories(id),
    language_id INTEGER REFERENCES article_languages(id),
    canonical_url VARCHAR(1000) NOT NULL UNIQUE,
    title VARCHAR(500) NOT NULL,
    normalized_title VARCHAR(500) NOT NULL,
    title_hash VARCHAR(64) NOT NULL,
    subtitle VARCHAR(500),
    summary_excerpt TEXT NOT NULL DEFAULT '',
    publisher_name VARCHAR(160) NOT NULL,
    author VARCHAR(160),
    image_url VARCHAR(1000),
    geo_scope VARCHAR(40) NOT NULL DEFAULT 'india',
    event_status VARCHAR(30) NOT NULL DEFAULT 'newly_published',
    is_breaking_candidate BOOLEAN NOT NULL DEFAULT FALSE,
    is_official_source BOOLEAN NOT NULL DEFAULT FALSE,
    record_origin VARCHAR(20) NOT NULL DEFAULT 'live',
    published_at TIMESTAMP NOT NULL,
    ingested_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    last_verified_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS ix_articles_scope_published ON articles (geo_scope, published_at DESC);
CREATE INDEX IF NOT EXISTS ix_articles_origin_published ON articles (record_origin, published_at DESC);

CREATE TABLE IF NOT EXISTS article_content (
    id SERIAL PRIMARY KEY,
    article_id INTEGER NOT NULL UNIQUE REFERENCES articles(id) ON DELETE CASCADE,
    raw_text TEXT NOT NULL DEFAULT '',
    cleaned_text TEXT NOT NULL DEFAULT '',
    word_count INTEGER NOT NULL DEFAULT 0,
    nlp_processed BOOLEAN NOT NULL DEFAULT FALSE,
    processed_at TIMESTAMP
);

CREATE TABLE IF NOT EXISTS article_locations (
    id SERIAL PRIMARY KEY,
    article_id INTEGER NOT NULL REFERENCES articles(id) ON DELETE CASCADE,
    location_id INTEGER NOT NULL REFERENCES locations(id) ON DELETE CASCADE,
    district_id INTEGER REFERENCES districts(id),
    city_id INTEGER REFERENCES cities(id),
    precision_level VARCHAR(30) NOT NULL DEFAULT 'unknown',
    confidence DOUBLE PRECISION NOT NULL DEFAULT 0.0,
    matched_term VARCHAR(120),
    is_primary BOOLEAN NOT NULL DEFAULT TRUE
);

CREATE TABLE IF NOT EXISTS topics (
    id SERIAL PRIMARY KEY,
    slug VARCHAR(120) NOT NULL UNIQUE,
    name VARCHAR(160) NOT NULL,
    top_terms JSONB NOT NULL DEFAULT '[]'::jsonb,
    model_name VARCHAR(80) NOT NULL DEFAULT 'tfidf-nmf',
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS article_topics (
    id SERIAL PRIMARY KEY,
    article_id INTEGER NOT NULL REFERENCES articles(id) ON DELETE CASCADE,
    topic_id INTEGER NOT NULL REFERENCES topics(id) ON DELETE CASCADE,
    relevance_score DOUBLE PRECISION NOT NULL DEFAULT 0.0,
    needs_review BOOLEAN NOT NULL DEFAULT FALSE,
    CONSTRAINT uq_article_topic UNIQUE (article_id, topic_id)
);

CREATE TABLE IF NOT EXISTS story_clusters (
    id SERIAL PRIMARY KEY,
    cluster_key VARCHAR(100) NOT NULL UNIQUE,
    headline VARCHAR(500) NOT NULL,
    summary TEXT NOT NULL DEFAULT '',
    primary_category VARCHAR(60) NOT NULL DEFAULT 'latest',
    geo_scope VARCHAR(40) NOT NULL DEFAULT 'india',
    primary_district_id INTEGER REFERENCES districts(id),
    event_status VARCHAR(30) NOT NULL DEFAULT 'newly_published',
    verification_status VARCHAR(60) NOT NULL DEFAULT 'Single-source report',
    source_count INTEGER NOT NULL DEFAULT 1,
    article_count INTEGER NOT NULL DEFAULT 1,
    needs_review BOOLEAN NOT NULL DEFAULT FALSE,
    first_reported_at TIMESTAMP NOT NULL,
    last_updated_at TIMESTAMP NOT NULL,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS cluster_articles (
    id SERIAL PRIMARY KEY,
    cluster_id INTEGER NOT NULL REFERENCES story_clusters(id) ON DELETE CASCADE,
    article_id INTEGER NOT NULL UNIQUE REFERENCES articles(id) ON DELETE CASCADE,
    similarity_score DOUBLE PRECISION NOT NULL DEFAULT 1.0,
    added_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS extracted_keywords (
    id SERIAL PRIMARY KEY,
    article_id INTEGER NOT NULL REFERENCES articles(id) ON DELETE CASCADE,
    keyword VARCHAR(120) NOT NULL,
    tfidf_score DOUBLE PRECISION NOT NULL DEFAULT 0.0,
    frequency INTEGER NOT NULL DEFAULT 1
);

CREATE TABLE IF NOT EXISTS named_entities (
    id SERIAL PRIMARY KEY,
    name VARCHAR(200) NOT NULL,
    normalized_name VARCHAR(200) NOT NULL,
    entity_type VARCHAR(50) NOT NULL,
    CONSTRAINT uq_entity_norm_type UNIQUE (normalized_name, entity_type)
);

CREATE TABLE IF NOT EXISTS article_entities (
    id SERIAL PRIMARY KEY,
    article_id INTEGER NOT NULL REFERENCES articles(id) ON DELETE CASCADE,
    entity_id INTEGER NOT NULL REFERENCES named_entities(id) ON DELETE CASCADE,
    mentions INTEGER NOT NULL DEFAULT 1,
    CONSTRAINT uq_article_entity UNIQUE (article_id, entity_id)
);

CREATE TABLE IF NOT EXISTS sentiment_results (
    id SERIAL PRIMARY KEY,
    article_id INTEGER NOT NULL UNIQUE REFERENCES articles(id) ON DELETE CASCADE,
    label VARCHAR(20) NOT NULL DEFAULT 'Neutral',
    confidence DOUBLE PRECISION NOT NULL DEFAULT 0.5,
    polarity_score DOUBLE PRECISION NOT NULL DEFAULT 0.0,
    model_version VARCHAR(60) NOT NULL DEFAULT 'lexicon-tfidf-v1',
    computed_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS trend_snapshots (
    id SERIAL PRIMARY KEY,
    window_label VARCHAR(20) NOT NULL,
    geo_filter VARCHAR(60) NOT NULL DEFAULT 'all',
    topic_term VARCHAR(160) NOT NULL,
    article_count INTEGER NOT NULL DEFAULT 0,
    previous_count INTEGER NOT NULL DEFAULT 0,
    growth_rate DOUBLE PRECISION NOT NULL DEFAULT 0.0,
    geographic_spread INTEGER NOT NULL DEFAULT 0,
    publisher_count INTEGER NOT NULL DEFAULT 0,
    is_emerging BOOLEAN NOT NULL DEFAULT FALSE,
    methodology_note VARCHAR(255) NOT NULL DEFAULT 'Window count vs prior baseline window',
    computed_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS article_summaries (
    id SERIAL PRIMARY KEY,
    article_id INTEGER REFERENCES articles(id) ON DELETE CASCADE,
    cluster_id INTEGER REFERENCES story_clusters(id) ON DELETE CASCADE,
    summary_text TEXT NOT NULL,
    source_citations JSONB NOT NULL DEFAULT '[]'::jsonb,
    is_ai_generated BOOLEAN NOT NULL DEFAULT TRUE,
    generated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS article_translations (
    id SERIAL PRIMARY KEY,
    article_id INTEGER NOT NULL REFERENCES articles(id) ON DELETE CASCADE,
    target_lang VARCHAR(16) NOT NULL,
    translated_title VARCHAR(600) NOT NULL,
    translated_excerpt TEXT NOT NULL DEFAULT '',
    provider VARCHAR(60) NOT NULL DEFAULT 'google-gtx',
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT uq_article_translation UNIQUE (article_id, target_lang)
);

CREATE TABLE IF NOT EXISTS source_comparisons (
    id SERIAL PRIMARY KEY,
    cluster_id INTEGER NOT NULL UNIQUE REFERENCES story_clusters(id) ON DELETE CASCADE,
    common_facts JSONB NOT NULL DEFAULT '[]'::jsonb,
    differing_details JSONB NOT NULL DEFAULT '[]'::jsonb,
    verification_status VARCHAR(60) NOT NULL DEFAULT 'Single-source report',
    evidence_rule VARCHAR(255) NOT NULL DEFAULT '',
    updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS user_subscriptions (
    id SERIAL PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    subscription_type VARCHAR(40) NOT NULL,
    target_value VARCHAR(160) NOT NULL,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT uq_user_sub UNIQUE (user_id, subscription_type, target_value)
);

CREATE TABLE IF NOT EXISTS notifications (
    id SERIAL PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    cluster_id INTEGER REFERENCES story_clusters(id) ON DELETE SET NULL,
    article_id INTEGER REFERENCES articles(id) ON DELETE SET NULL,
    title VARCHAR(300) NOT NULL,
    message TEXT NOT NULL,
    channel VARCHAR(30) NOT NULL DEFAULT 'in_app',
    is_read BOOLEAN NOT NULL DEFAULT FALSE,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT uq_user_cluster_notif UNIQUE (user_id, cluster_id, channel)
);

CREATE TABLE IF NOT EXISTS saved_articles (
    id SERIAL PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    article_id INTEGER NOT NULL REFERENCES articles(id) ON DELETE CASCADE,
    note TEXT NOT NULL DEFAULT '',
    saved_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT uq_saved_article UNIQUE (user_id, article_id)
);

CREATE TABLE IF NOT EXISTS audit_logs (
    id SERIAL PRIMARY KEY,
    actor_user_id INTEGER REFERENCES users(id) ON DELETE SET NULL,
    actor_email VARCHAR(255) NOT NULL DEFAULT 'system',
    action VARCHAR(100) NOT NULL,
    target_type VARCHAR(60) NOT NULL,
    target_id VARCHAR(80) NOT NULL DEFAULT '',
    details JSONB,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);
