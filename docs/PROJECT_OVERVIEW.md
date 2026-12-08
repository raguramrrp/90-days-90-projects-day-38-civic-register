# Project Overview — CIVIC REGISTER

## Problem Statement & Motivation

Regional and civic reporting across Tamil Nadu's 38 districts is fragmented across dozens of city feeds, state bulletins, and national/world wires. Readers and analysts lack a single editorial interface that combines the clarity of a digital newspaper with verifiable multi-source clustering, grounded district mapping, Tamil-safe NLP, and transparent trend velocity tracking.

## Objectives & Intended Users

- **Civic Readers & Residents**: Browse Tamil Nadu, all 38 districts (starting with Tirunelveli or any chosen district), India, and World editions in a calm editorial layout, bookmark articles, and subscribe to district/topic alerts.
- **Journalists & Newsroom Analysts**: Inspect multi-publisher story clusters, compare coverage differences, trace extractive summaries back to original citations, and track emerging time-window trends.
- **Data/AI Engineers & Administrators**: Manage RSS/Atom/API sources, inspect ingestion jobs and errors, curate uncertain topic assignments, merge/split story clusters, and review audit logs.

## MVP Scope & Boundaries

- Zero fabricated live news or invented map coordinates.
- Permitted public RSS/Atom ingestion with conditional GET, retries, rate-limit respect, and attribution links back to original publishers.
- Full-stack FastAPI + SQLAlchemy + Alembic + scikit-learn + Plotly + Leaflet web portal plus a shared Streamlit Intelligence Workbench.
