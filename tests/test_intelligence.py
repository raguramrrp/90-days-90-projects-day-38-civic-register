"""Story clustering, source comparison, grounded locations, and breaking news status tests."""

from __future__ import annotations

from datetime import datetime, timedelta

from app.database.models import District
from app.ingestion.location_tagger import resolve_article_locations
from app.nlp.story_clusters import determine_event_status, group_articles_into_story_clusters


def test_all_38_tamil_nadu_districts_seeded_without_duplicates(db_session):
    districts = db_session.query(District).all()
    assert len(districts) == 38
    slugs = {d.slug for d in districts}
    assert "tirupathur" in slugs
    assert "tirupattur" not in slugs  # canonicalized alias only
    assert "nilgiris" in slugs
    assert "tirunelveli" in slugs


def test_grounded_location_distinguishes_confirmed_inferred_state_unknown(db_session):
    confirmed = resolve_article_locations(
        db_session,
        title="Heavy rain batters Tirunelveli and Palayamkottai",
        text="Water logging reported in Tirunelveli.",
        source_geo_scope="tamil_nadu",
    )
    assert confirmed["precision_level"] == "confirmed"
    assert confirmed["district_id"] is not None

    alias_match = resolve_article_locations(
        db_session,
        title="New industrial park announced in Tirupattur",
        text="District administration inspected the site.",
        source_geo_scope="tamil_nadu",
    )
    assert alias_match["precision_level"] == "confirmed"

    inferred = resolve_article_locations(
        db_session,
        title="Metro ridership crosses new milestone",
        text="Daily commuters increased this week.",
        source_geo_scope="tamil_nadu",
        source_district_hint="chennai",
    )
    assert inferred["precision_level"] == "inferred_district"

    state_only = resolve_article_locations(
        db_session,
        title="Tamil Nadu government revises school timetable",
        text="Applies across all public schools in Tamil Nadu.",
        source_geo_scope="tamil_nadu",
    )
    assert state_only["precision_level"] == "state_level"
    assert state_only["district_id"] is None

    unknown = resolve_article_locations(
        db_session,
        title="Global semiconductor output shifts",
        text="Suppliers announced quarterly forecasts.",
        source_geo_scope="world",
    )
    assert unknown["precision_level"] == "unknown"
    assert unknown["location_id"] is None

    tamil_confirmed = resolve_article_locations(
        db_session,
        title="சென்னையில் டிசம்பரிலேயே குடிநீர் விநியோகத்தில் புதிய கட்டுப்பாடு",
        text="திருநெல்வேலி மற்றும் சென்னை பகுதிகளில் ஆய்வு.",
        source_geo_scope="tamil_nadu",
    )
    assert tamil_confirmed["precision_level"] == "confirmed"
    assert tamil_confirmed["district_id"] is not None


def test_story_clustering_timeline_citations_and_evidence_status():
    now = datetime(2026, 12, 8, 12, 0, 0)
    # Normal newly inserted single article without hazard signal must NOT be labeled breaking
    ev_normal, brk_normal = determine_event_status(
        "Annual book fair opens in Madurai",
        "Visitors browsed stalls on opening day.",
        source_count=1,
        is_official=False,
        published_at=now - timedelta(minutes=10),
        now=now,
    )
    assert ev_normal == "newly_published"
    assert brk_normal is False

    articles = [
        {
            "id": 1,
            "title": "Cyclone flood warning issued for Chennai coast",
            "excerpt": "IMD issued a flood warning for Chennai coastal zones.",
            "language": "en",
            "publisher_name": "Press Information Bureau (India)",
            "canonical_url": "https://pib.gov.in/1",
            "published_at": now - timedelta(hours=3),
            "geo_scope": "tamil_nadu",
            "district_id": 3,
            "category_slug": "weather",
            "is_official_source": True,
            "is_breaking_candidate": True,
            "sentiment_label": "Negative",
        },
        {
            "id": 2,
            "title": "Chennai cyclone flood warning prompts school closure",
            "excerpt": "Chennai authorities declared holiday as flood warning continues.",
            "language": "en",
            "publisher_name": "The Hindu — Chennai",
            "canonical_url": "https://thehindu.com/2",
            "published_at": now - timedelta(hours=1),
            "geo_scope": "tamil_nadu",
            "district_id": 3,
            "category_slug": "weather",
            "is_official_source": False,
            "is_breaking_candidate": True,
            "sentiment_label": "Negative",
        },
    ]
    clusters = group_articles_into_story_clusters(articles, similarity_threshold=0.25)
    assert len(clusters) == 1
    cl = clusters[0]
    assert cl["source_count"] == 2
    assert cl["verification_status"] == "Official-source statement"
    assert cl["event_status"] == "breaking"
    assert "[Source: Press Information Bureau (India)]" in cl["summary"]
    assert "[Source: The Hindu — Chennai]" in cl["summary"]
    # Timeline ordered chronologically
    assert cl["members"][0]["article"]["id"] == 1
    assert cl["members"][1]["article"]["id"] == 2
