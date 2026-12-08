# Development Notes & Design Decisions

1. **Verified 38 Tamil Nadu Districts**: Cross-checked against `tn.gov.in`. Canonicalized `Tirupathur` (mapping `Tirupattur` as an alias to avoid duplicates) and included `The Nilgiris` (`nilgiris`) to ensure all 38 districts are accurately represented.
2. **Zero Guesswork Location Policy**: Articles are tagged `confirmed` (explicit city/district match), `inferred_district` (district-specific feed), `state_level` (`Tamil Nadu` without district), or `unknown` (excluded from precise map pins).
3. **Evidence-Based Breaking News**: `determine_event_status` never marks an article `breaking` merely on insertion; elevation requires hazard/disruption evidence plus multi-source or official-feed corroboration within 24h.
4. **Tamil-Safe NLP**: Preprocessing uses Unicode NFC normalization and grapheme-aware tokenization (`\u0B80-\u0BFF`) so Tamil vowel signs and pulli marks are preserved intact alongside English tokens.
5. **Dual Frontend Support**: FastAPI serves the pixel-accurate editorial web application with non-clipped DOM overlays and SSE streaming (`http://127.0.0.1:8000`), while `streamlit_app/app.py` provides an optional Streamlit Intelligence Workbench sharing the exact same database and service layer.
6. **PostgreSQL + Zero-Config SQLite**: `schema.sql` and Alembic migrations target PostgreSQL (`postgresql+psycopg://...`) while `.env.example` defaults `DATABASE_URL` to SQLite (`data/civic_register.db`) so Windows local runs work without requiring PostgreSQL credentials upfront.
