"""Ingestion pipeline, RSS parsing, retry, permission, and deduplication tests."""

from __future__ import annotations

from datetime import datetime, timedelta

import httpx

from app.database.models import Article, IngestionJob, NewsSource
from app.ingestion.deduplicator import canonicalize_url, compute_title_hash, is_duplicate_article
from app.ingestion.pipeline import ingest_source
from app.ingestion.rss_fetcher import fetch_rss_source, parse_feed_xml

SAMPLE_RSS_XML = """<?xml version="1.0" encoding="UTF-8" ?>
<rss version="2.0" xmlns:media="http://search.yahoo.com/mrss/">
<channel>
  <title>Tamil Nadu Civic Feed</title>
  <item>
    <title>New railway corridor connects Tirunelveli and Madurai</title>
    <link>https://example.org/news/tn-rail?utm_source=rss&amp;utm_medium=feed</link>
    <description>&lt;p&gt;Southern Railway announced expanded electric passenger train services between Tirunelveli and Madurai.&lt;/p&gt;</description>
    <pubDate>Tue, 08 Dec 2026 08:30:00 GMT</pubDate>
    <media:content url="https://example.org/images/rail.jpg" type="image/jpeg" />
  </item>
  <item>
    <title>Mettur dam water level rises following catchment rain</title>
    <link>https://example.org/news/mettur-dam</link>
    <description>Reservoir inflow in Salem district increased steadily after monsoon showers.</description>
    <pubDate>Tue, 08 Dec 2026 07:15:00 GMT</pubDate>
  </item>
</channel>
</rss>"""


def test_parse_rss_xml_extracts_metadata_and_cleans_html():
    items = parse_feed_xml(SAMPLE_RSS_XML, publisher_name="Test Wire", allow_full_excerpt=False)
    assert len(items) == 2
    assert items[0].title == "New railway corridor connects Tirunelveli and Madurai"
    assert items[0].image_url == "https://example.org/images/rail.jpg"
    assert "<p>" not in items[0].excerpt
    assert items[0].published_at == datetime(2026, 12, 8, 8, 30, 0)


def test_excerpt_permission_truncation():
    long_desc = "Word " * 150
    xml = f"""<rss version="2.0"><channel><title>T</title><item>
    <title>Long story</title><link>https://example.org/long</link>
    <description>{long_desc}</description></item></channel></rss>"""
    restricted = parse_feed_xml(xml, publisher_name="Pub", allow_full_excerpt=False)
    allowed = parse_feed_xml(xml, publisher_name="Pub", allow_full_excerpt=True)
    assert len(restricted[0].excerpt) <= 420
    assert len(allowed[0].excerpt) > 420


def test_fetch_rss_retry_and_error_handling():
    attempts = {"count": 0}

    def handler(request: httpx.Request) -> httpx.Response:
        attempts["count"] += 1
        if attempts["count"] < 2:
            return httpx.Response(503, text="Service Unavailable")
        return httpx.Response(200, text=SAMPLE_RSS_XML)

    mock_client = httpx.Client(transport=httpx.MockTransport(handler))
    res = fetch_rss_source("https://example.org/rss.xml", "Test Wire", max_retries=2, client=mock_client)
    assert res.status == "ok"
    assert attempts["count"] == 2
    assert len(res.items) == 2

    def restricted_handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(403, text="Forbidden")

    mock_403 = httpx.Client(transport=httpx.MockTransport(restricted_handler))
    res_403 = fetch_rss_source("https://example.org/paywall.xml", "Restricted", client=mock_403)
    assert res_403.status == "error"
    assert "403" in (res_403.error_message or "")


def test_unconfigured_credential_source():
    res = fetch_rss_source(
        "https://newsapi.org/v2/top-headlines",
        "NewsAPI",
        requires_credential=True,
        credential_env_var="NONEXISTENT_CIVIC_API_KEY",
    )
    assert res.status == "unconfigured"


def test_duplicate_detection_canonical_url_and_title(db_session):
    src = db_session.query(NewsSource).filter_by(slug="the-hindu-tamil-nadu").one()
    first = ingest_source(db_session, src, trigger_type="test", xml_override=SAMPLE_RSS_XML)
    assert first["inserted"] == 2

    # Re-ingesting identical feed with tracking query param should skip both duplicates
    second = ingest_source(db_session, src, trigger_type="test", xml_override=SAMPLE_RSS_XML)
    assert second["inserted"] == 0
    assert second["duplicates_skipped"] == 2

    canon = canonicalize_url("https://Example.ORG/news/tn-rail/?utm_source=x&fbclid=y")
    assert canon == "https://example.org/news/tn-rail"
    norm_t, t_hash = compute_title_hash("New railway corridor connects Tirunelveli and Madurai!")
    assert is_duplicate_article(db_session, "https://another.org/copy", t_hash, norm_t, datetime(2026, 12, 8, 9, 0))
    assert db_session.query(Article).count() == 2
    assert db_session.query(IngestionJob).count() == 2
