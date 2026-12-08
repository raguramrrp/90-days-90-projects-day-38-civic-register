# CIVIC REGISTER — 90-Second Demonstration Script

1. **0:00–0:20 | Editorial Front Page (`http://127.0.0.1:8000/`)**
   - Show the warm ivory (`#FAF8F1`) masthead, dynamic IST date/edition, search bar, and forest-green (`#174A38`) navigation bar with active gold highlight (`#E7BD54`).
   - Walk through the 3-column layout: numbered `TOP STORIES` (1–5), central `LEAD STORY` with category pill and publisher attribution, `STATE BRIEFING` regional updates, `ACROSS TAMIL NADU`, and `INDIA & WORLD`.

2. **0:20–0:40 | 38-District Regional Intelligence (`/districts` & `/district/tirunelveli`)**
   - Open the `Districts` dropdown or `/districts` directory showing all 38 verified Tamil Nadu districts (including canonical `Tirupathur` and `The Nilgiris`).
   - Switch to `Tirunelveli` and filter by Weather / Transport / Government Announcements.

3. **0:40–1:00 | Grounded Map & Live News Monitor (`/map` & `/live`)**
   - Open `/map` to show Leaflet/OpenStreetMap district coverage counts and grounded article pins (with unlocated state-level articles kept separate).
   - Open `/live` to show real-time SSE connection, source last-sync timestamps, and manual RSS polling.

4. **1:00–1:20 | NLP Intelligence, Trends & Source Comparison (`/topics`, `/trends`, `/compare`)**
   - Show NMF topic clusters and Plotly distribution charts on `/topics`.
   - Show timestamped `15m / 1h / 6h / 24h / 7d / 30d` velocity comparisons on `/trends`.
   - Open a multi-source story cluster on `/compare/{id}` showing traceable `[Source: Publisher]` citations and chronological timeline.

5. **1:20–1:30 | Alerts & Newsroom Admin (`/alerts`, `/admin`)**
   - Demonstrate reader sign-in, district alert subscription, and the editorial admin console (`/admin/sources`, `/admin/ingestion`, `/admin/nlp`) with audit logs.
