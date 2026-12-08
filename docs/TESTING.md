# Testing Documentation

## Running Automated Tests

Execute the Pytest suite:
```bat
test.bat
```

Execute Playwright browser, overlay, responsive viewport, and screenshot verification:
```powershell
set RUN_PLAYWRIGHT=1
.\.venv\Scripts\python.exe -m pytest tests/test_playwright_ui.py -v
```

## Test Coverage

- `tests/test_ingestion.py`: RSS XML parsing, excerpt permission truncation, HTTP 5xx retries, HTTP 403 restriction handling, unconfigured API credentials, canonical URL & title-hash deduplication.
- `tests/test_nlp.py`: Tamil Unicode preservation, language detection (English & Tamil), TF-IDF keyword extraction, agglomerative topic clustering, NMF topic discovery, SemanticEmbedder (English & Tamil), sentiment indicator bounds, entity extraction, and time-window emerging trends.
- `tests/test_intelligence.py`: 38-district integrity check, location grounding (`confirmed` / `inferred_district` / `state_level` / `unknown`), story clustering, chronological timeline, traceable citations, and evidence-based breaking status.
- `tests/test_api_and_flows.py`: All 28 web routes + 404 page, search & map markers API, reader bookmarking & deduplicated alert dispatch, RBAC enforcement, and admin audit logging.
- `tests/test_playwright_ui.py`: Dropdown/modal/popover overlay visibility, Escape & outside-click dismissal, scroll locking, browser back/forward, 6 responsive viewports (`1536x1024`, `1440x900`, `1280x800`, `768x1024`, `390x844`, `360x800`), and screenshot capture.
