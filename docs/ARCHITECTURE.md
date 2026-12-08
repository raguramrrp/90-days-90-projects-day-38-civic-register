# System Architecture — CIVIC REGISTER

## High-Level Component Diagram

```mermaid
flowchart LR
    RSS["Public RSS / Atom / API Feeds"] --> Fetcher["Ingestion Engine (httpx + feedparser)"]
    Fetcher --> Dedup["Deduplicator (Canonical URL + SHA-256 Title)"]
    Dedup --> Geo["Grounded Location Tagger (38 TN Districts)"]
    Geo --> DB[("PostgreSQL / SQLite (30 Normalized Tables)")]
    DB --> NLP["NLP Pipeline (scikit-learn TF-IDF, NMF, Sentiment, Entities)"]
    NLP --> Clusters["Story Clustering & Source Comparison"]
    NLP --> Trends["Time-Window Trend Engine (15m..30d)"]
    DB --> API["FastAPI REST + SSE Broker"]
    API --> Web["Editorial Web Portal (Jinja2 + CSS + Leaflet + Plotly)"]
    DB --> ST["Streamlit Intelligence Workbench (Optional)"]
```

## Core Modules

- `app/database/`: SQLAlchemy 2.x models across 30 normalized tables, PostgreSQL `schema.sql`, Alembic migrations, and verified 38-district Tamil Nadu gazetteer.
- `app/ingestion/`: `rss_fetcher.py`, `deduplicator.py`, `location_tagger.py`, `classifier.py`, and `pipeline.py` with SSE `LiveEventBroker`.
- `app/nlp/`: `preprocessor.py` (Tamil Unicode safe), `keywords.py`, `clustering.py`, `topic_model.py`, `sentiment.py`, `entities.py`, `story_clusters.py`, `trends.py`.
- `app/services/`: `news_service.py`, `auth_service.py`, `alert_service.py`, `admin_service.py`.
- `app/api/` & `app/web/`: REST + SSE endpoints and 28 server-rendered editorial pages with shared overlay manager.
