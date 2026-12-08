# CIVIC REGISTER — State, National & Global News Intelligence Platform

**CIVIC REGISTER** is a full-stack editorial news portal and news intelligence engine covering Tamil Nadu (all 38 districts), India, and World reporting. It combines a traditional digital newspaper front page with real RSS/Atom ingestion, Tamil- and English-capable NLP, multi-publisher story clustering, evidence-based breaking-event detection, grounded district mapping, time-window emerging trends, alert subscriptions, and a role-protected newsroom administration console.

---

## Problem Statement & Motivation

Regional news across Tamil Nadu's 38 districts is fragmented across municipal bulletins, city editions, state feeds, and national wires. Readers and researchers often struggle to verify whether multiple outlets corroborate a developing event, track emerging district-level topics, or separate verified regional dispatches from unlocated state summaries. CIVIC REGISTER solves this by unifying permitted public feeds under a calm editorial layout powered by transparent, reproducible NLP and relational storage.

## Objectives & Intended Users

- **Civic Readers**: Browse Tamil Nadu, 38 districts (starting with Tirunelveli or any chosen district), India, and World editions; bookmark stories; and subscribe to district, category, keyword, or developing-story alerts.
- **Newsroom Analysts & Journalists**: Compare multi-publisher story clusters on chronological timelines, inspect traceable `[Source: Publisher]` summaries, and monitor time-window topic growth.
- **Data/AI Engineers & Administrators**: Configure RSS/Atom/API sources, monitor ingestion telemetry, retry failed jobs, curate uncertain topic assignments, merge/split story clusters, and review audit logs.

---

## Key Features

- **Editorial Front Page (`1536 × 1024`)**: Masthead (`CIVIC REGISTER | STATE • NATIONAL • WORLD`), dynamic IST edition, autocomplete search, forest-green (`#174A38`) navigation bar with active gold (`#E7BD54`) tab, 3-column lead area (`TOP STORIES` 1–5, `LEAD STORY`, `STATE BRIEFING`), `ACROSS TAMIL NADU`, and `INDIA & WORLD`.
- **All 38 Verified Tamil Nadu Districts**: Cross-checked against `tn.gov.in` (canonical `Tirupathur` with `Tirupattur` alias, plus `The Nilgiris`), distinguishing `confirmed`, `inferred_district`, `state_level`, and `unknown` location grounding.
- **RSS/Atom Ingestion Engine**: Configurable source registry with HTTP timeouts, retries, conditional `ETag` / `Last-Modified` caching, canonical URL + SHA-256 title deduplication, and explicit `unconfigured` status when external API keys are absent.
- **Modular NLP Pipeline (`scikit-learn`)**: HTML cleanup, Unicode-safe Tamil (`\u0B80-\u0BFF`) and English preprocessing, language detection, TF-IDF keyword extraction, agglomerative topic clustering, NMF topic modeling, upgrade-ready `SemanticEmbedder`, calibrated lexical tone indicator, and named entity extraction.
- **Story Clustering & Source Comparison**: Groups multi-publisher coverage of the same event, builds chronological timelines, highlights common vs publisher-specific details, and assigns evidence-based verification badges (`Official-source statement`, `Multiple-source coverage`, `Single-source report`, `Conflicting reports`, `Awaiting further confirmation`).
- **Time-Window Emerging Trends**: Computes `15m`, `1h`, `6h`, `24h`, `7d`, and `30d` velocity from actual `published_at` timestamps vs prior baseline windows.
- **Live News Monitor & Grounded Map**: Real-time Server-Sent Events (`/api/live/stream`), configurable polling, and Leaflet + OpenStreetMap (with grounded coordinate fallback) excluding unlocated reports from precise district pins.
- **28 Functional Web Routes + Companion Streamlit Workbench**: Full coverage across news feeds, intelligence tools, reader accounts, and admin workflows.

---

## Screenshots (1920 × 1080, 16:9)

### 1. Editorial Front Page (English Edition)
![CIVIC REGISTER English Front Page](screenshots/01_homepage_english.png)

### 2. Bilingual Tamil Edition (`EN | தமிழ்`)
![CIVIC REGISTER Tamil Front Page](screenshots/02_homepage_tamil.png)

### 3. Grounded 38-District Tamil Nadu News Map
![CIVIC REGISTER Tamil Nadu Local News Map](screenshots/08_local_news_map.png)

### 4. Multi-Publisher Story Clustering & Source Comparison
![CIVIC REGISTER Source Comparison and Timeline](screenshots/14_source_comparison.png)

<details>
<summary>View all 18 full-HD (1920 × 1080) feature screenshots in <code>screenshots/</code></summary>

- [01_homepage_english.png](screenshots/01_homepage_english.png) — Front Page (English)
- [02_homepage_tamil.png](screenshots/02_homepage_tamil.png) — Front Page (Tamil `தமிழ்`)
- [03_tamil_nadu_feed.png](screenshots/03_tamil_nadu_feed.png) — Tamil Nadu Regional Feed
- [04_districts_directory.png](screenshots/04_districts_directory.png) — 38 Tamil Nadu Districts Directory
- [05_district_tirunelveli.png](screenshots/05_district_tirunelveli.png) — Tirunelveli District Desk (English)
- [06_district_tirunelveli_tamil.png](screenshots/06_district_tirunelveli_tamil.png) — Tirunelveli District Desk (Tamil)
- [07_article_detail.png](screenshots/07_article_detail.png) — Article Detail & Traceable Intelligence
- [08_local_news_map.png](screenshots/08_local_news_map.png) — Grounded Regional News Map
- [09_live_news_monitor.png](screenshots/09_live_news_monitor.png) — Live News & SSE Source Monitor
- [10_breaking_developing.png](screenshots/10_breaking_developing.png) — Breaking & Developing Events
- [11_topic_intelligence.png](screenshots/11_topic_intelligence.png) — Topic Intelligence & Plotly Charts
- [12_emerging_trends.png](screenshots/12_emerging_trends.png) — Emerging Time-Window Trends
- [13_story_clusters.png](screenshots/13_story_clusters.png) — Story Clusters
- [14_source_comparison.png](screenshots/14_source_comparison.png) — Source Comparison & Verification
- [15_alerts_subscriptions.png](screenshots/15_alerts_subscriptions.png) — Alerts & Subscriptions
- [16_admin_overview.png](screenshots/16_admin_overview.png) — Admin Overview & Audit Logs
- [17_admin_sources.png](screenshots/17_admin_sources.png) — News Source Registry
- [18_admin_ingestion.png](screenshots/18_admin_ingestion.png) — Ingestion Job Monitor

</details>

---

## Architecture Overview

```
Public RSS / Atom / API Feeds
   │
   ▼  (httpx + feedparser + retries + conditional GET)
Ingestion & Deduplication Engine (Canonical URL + SHA-256 Title + Location Grounding)
   │
   ▼
PostgreSQL / SQLite (30 Normalized Relational Tables + Alembic Migrations)
   │
   ├──► NLP Pipeline (scikit-learn TF-IDF, NMF, Sentiment, Entities, Clustering, Trends)
   ├──► FastAPI REST + SSE Broker (/api/*, /api/live/stream)
   ├──► Editorial Web Portal (28 Jinja2 Routes, Custom CSS, Leaflet, Plotly)
   └──► Companion Streamlit Intelligence Workbench (streamlit_app/app.py)
```

---

## Technology Stack

| Layer | Technologies |
|---|---|
| Web & API | FastAPI, Uvicorn, Jinja2, Pydantic v2, SSE (`StreamingResponse`) |
| Companion Workbench | Streamlit, `streamlit-folium`, Plotly |
| Database & Migrations | PostgreSQL (primary schema & Docker Compose), SQLite (zero-config local default), SQLAlchemy 2.x, Alembic |
| NLP & ML | scikit-learn (TF-IDF, NMF, AgglomerativeClustering, DBSCAN, TruncatedSVD), NumPy, Pandas, `langdetect` |
| Ingestion & Parsing | `feedparser`, `httpx`, `beautifulsoup4`, `lxml` |
| Mapping & Charts | Leaflet + MarkerCluster (OpenStreetMap), Plotly |
| Security | `bcrypt`, `PyJWT` HTTP-only cookies, RBAC, audit logging |
| Testing | `pytest`, `playwright` |

---

## Project Directory Structure

```text
90-days-90-projects-day-38-civic-register/
├── README.md
├── QUICKSTART.md
├── DEMO_SCRIPT.md
├── LICENSE
├── .env.example
├── .gitignore
├── pyproject.toml
├── requirements.txt
├── alembic.ini
├── docker-compose.yml
├── setup.bat / run.bat / test.bat
├── alembic/
│   ├── env.py
│   ├── script.py.mako
│   └── versions/
├── app/
│   ├── cli.py
│   ├── config.py
│   ├── main.py
│   ├── api/            # REST & SSE endpoints
│   ├── database/       # 30 ORM models, schema.sql, 38 TN districts, seeders
│   ├── ingestion/      # RSS fetcher, deduplicator, classifier, location tagger
│   ├── nlp/            # Preprocessing, keywords, clustering, NMF, entities, trends
│   ├── services/       # News query, auth, alert dispatch, admin audit services
│   └── web/            # 28 page routes, Jinja2 templates, editorial CSS & JS
├── streamlit_app/      # Optional Streamlit Intelligence Workbench
├── data/               # Local SQLite DB & data documentation
├── docs/               # Architecture, User Guide, Testing, Troubleshooting
├── screenshots/        # Verified Playwright captures
└── tests/              # Pytest unit, integration, API, and Playwright UI tests
```

---

## Prerequisites

- **OS**: Windows 10/11 (or Linux/macOS with Python 3.11+)
- **Python**: Python 3.11+ (tested on Python 3.14.7)
- **Optional**: PostgreSQL 16+ or Docker Desktop (SQLite works out of the box with zero configuration)

---

## Step-by-Step Windows Installation & Quick Start

1. Run the automated Windows setup script:
   ```bat
   setup.bat
   ```
2. (Optional) Perform an initial live RSS ingestion pass before starting the server:
   ```bat
   .venv\Scripts\python.exe -m app.cli ingest-once
   ```
3. Launch the platform:
   ```bat
   run.bat
   ```
4. Open `http://127.0.0.1:8000` in your browser.
5. (Optional) Launch the Streamlit Intelligence Workbench:
   ```bat
   .venv\Scripts\streamlit.exe run streamlit_app\app.py
   ```

---

## Environment Variables (`.env.example`)

| Variable | Description | Default |
|---|---|---|
| `DATABASE_URL` | SQLAlchemy DB connection string | `sqlite:///./data/civic_register.db` |
| `SECRET_KEY` | JWT signing secret for HTTP-only cookies | Dev placeholder (change in production) |
| `ADMIN_EMAIL` / `ADMIN_PASSWORD` | Bootstrap newsroom admin credentials | `editor@civicregister.local` / `ChangeMe123!` |
| `INGESTION_ENABLED` | Enable background polling worker | `true` |
| `NEWSAPI_KEY` / `GNEWS_API_KEY` | Optional external news API credentials | Empty (sources remain gracefully inactive) |
| `LIBRETRANSLATE_URL` / `LIBRETRANSLATE_API_KEY` | Optional self-hosted or licensed LibreTranslate endpoint | Empty (uses cached/native Tamil feeds only) |
| `SMTP_HOST`, `SMTP_PORT`, `SMTP_USER` | Optional email notification relay | Empty (in-app notifications active) |

---

## Dataset, Copyright & Source Attribution

**CIVIC REGISTER** is a non-commercial, educational portfolio software project. It **does not claim ownership** of any third-party trademarks, headlines, excerpts, or images, and **does not commit copyrighted news datasets** to this repository (`data/*.db` is git-ignored).

- **Permitted Syndication Only**: Ingests only publicly exposed RSS/Atom feeds (`feedparser`) with truncated excerpts (`allow_full_excerpt=False`), respects `robots.txt` / HTTP status codes (never bypassing paywalls or anti-bot restrictions), and links every story directly back to the original publisher.
- **Publisher Credits**: Default feed configurations reference publicly available syndication endpoints from **The Hindu**, **BBC News / BBC Tamil**, **News18 Tamil**, **Oneindia Tamil**, and **Press Information Bureau (India)** solely for local aggregation with full publisher attribution. All copyrights and trademarks remain the sole property of their respective owners.
- **Geographic & Mapping Credits**: Tamil Nadu 38-district directory verified against `tn.gov.in`; map tiles © **OpenStreetMap** contributors; fonts via **Google Fonts** (OFL).

See [ATTRIBUTION.md](ATTRIBUTION.md) and [data/README.md](data/README.md) for full licensing, fair-use, and publisher opt-out/takedown details.

---

## Example Usage & Workflows

- **CLI Initialization & Ingestion**:
  ```powershell
  .\.venv\Scripts\python.exe -m app.cli init-db
  .\.venv\Scripts\python.exe -m app.cli ingest-once
  ```
- **API Queries**:
  - `GET /api/districts` — returns all 38 canonical Tamil Nadu districts with article counts.
  - `GET /api/articles?district=tirunelveli&sort=latest` — filtered regional articles.
  - `GET /api/intelligence/trends?window=24h&geo=tamil_nadu` — timestamped emerging topic trends.

---

## Testing & Verification Status

Run the automated suite via:
```bat
test.bat
```
And execute Playwright browser, overlay, and responsive viewport tests via:
```powershell
$env:RUN_PLAYWRIGHT="1"
.\.venv\Scripts\python.exe -m pytest -v
```
All 18 automated tests (17 backend/NLP/ingestion/intelligence/API tests + 1 comprehensive Playwright UI/overlay/Tamil-toggle/6-viewport browser test) pass against isolated test databases and a live local server.

---

## Known Limitations

- **Upstream Feed Access**: Certain government or publisher feeds (e.g., `pib-india` returning HTTP 403 to automated HTTP clients in our live check) may restrict automated requests; CIVIC REGISTER logs the exact error status without attempting paywall or anti-bot bypasses.
- **External API Credentials**: Optional `NEWSAPI_KEY`, `GNEWS_API_KEY`, and SMTP email credentials are not bundled and remain unconfigured until provided in `.env`.
- **Offline Tile & Font Rendering**: In offline environments, OpenStreetMap tiles and Google Fonts fall back cleanly to the coordinate-grounded SVG Tamil Nadu district map and local system serif/sans fonts.

---

## Troubleshooting & Additional Documentation

- [QUICKSTART.md](QUICKSTART.md)
- [DEMO_SCRIPT.md](DEMO_SCRIPT.md)
- [docs/PROJECT_OVERVIEW.md](docs/PROJECT_OVERVIEW.md)
- [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md)
- [docs/USER_GUIDE.md](docs/USER_GUIDE.md)
- [docs/DEVELOPMENT_NOTES.md](docs/DEVELOPMENT_NOTES.md)
- [docs/TESTING.md](docs/TESTING.md)
- [docs/TROUBLESHOOTING.md](docs/TROUBLESHOOTING.md)

---

## Security & Privacy Considerations

- Passwords hashed with `bcrypt`; sessions stored in signed HTTP-only cookies.
- Role-based access control restricts `/api/admin/*` endpoints to `admin` and `editor` roles.
- External news HTML/XML is sanitized via BeautifulSoup and never executed as instructions or templates.
- Secrets remain strictly in `.env` (git-ignored).

## Future Enhancements

- Enable optional `sentence-transformers` multilingual embeddings inside `SemanticEmbedder` for cross-lingual Tamil–English story clustering.
- Load licensed GeoJSON district polygon boundaries into Leaflet for choropleth shading.

## Learning Outcomes & Technical Skills

Full-Stack Python (FastAPI + Streamlit), Relational Schema Design (PostgreSQL + SQLAlchemy + Alembic), RSS/Atom Ingestion Engineering, Applied NLP (scikit-learn TF-IDF, NMF, Cosine Clustering, Time-Window Trend Detection), Geospatial Grounding (Leaflet/OpenStreetMap), Automated Browser Testing (Playwright), and Editorial UI Systems.

## Contributing & Open-Source Acknowledgments

Contributions of verified public RSS feeds, Tamil translations, and NLP improvements are welcome — see [CONTRIBUTING.md](CONTRIBUTING.md) and [ATTRIBUTION.md](ATTRIBUTION.md) for guidelines and full credits to all external data providers, mapping services, and open-source Python/JavaScript libraries.

## License

Source code licensed under the [MIT License](LICENSE). Third-party news headlines, excerpts, and publisher trademarks remain the intellectual property of their respective publishers.
