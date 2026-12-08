"""NLP preprocessing, Tamil preservation, clustering, entities, sentiment, and trend tests."""

from __future__ import annotations

from datetime import datetime, timedelta

from app.nlp.clustering import cluster_articles_tfidf
from app.nlp.entities import extract_entities
from app.nlp.keywords import extract_keywords_for_corpus
from app.nlp.preprocessor import clean_html, detect_language, normalize_for_nlp, tokenize
from app.nlp.sentiment import analyze_sentiment
from app.nlp.topic_model import NMFTopicModeler, SemanticEmbedder
from app.nlp.trends import compute_emerging_trends


def test_tamil_text_preservation_and_language_detection():
    raw_ta = "<p>திருநெல்வேலி மாவட்டத்தில் புதிய ரயில் பாதை மற்றும் நீர்த்தேக்கம் திறக்கப்பட்டது.</p>"
    cleaned = clean_html(raw_ta)
    assert "திருநெல்வேலி" in cleaned
    lang, conf = detect_language(cleaned)
    assert lang == "ta"
    assert conf > 0.75

    tokens = tokenize(cleaned, language="ta")
    assert "திருநெல்வேலி" in tokens
    assert "நீர்த்தேக்கம்" in tokens

    en_lang, _ = detect_language("Tamil Nadu government approves new renewable energy corridor in Tirunelveli.")
    assert en_lang == "en"


def test_tfidf_keywords_and_clustering_separates_unrelated_topics():
    docs = [
        "Heavy northeast monsoon rainfall triggers flood warning across Chennai and Cuddalore reservoirs.",
        "IMD issues orange alert as monsoon rain increases reservoir water level in Chennai.",
        "ISRO schedules next satellite launch mission from Sriharikota spaceport next week.",
        "Parliament passes new banking and capital markets reform bill in New Delhi.",
    ]
    kws = extract_keywords_for_corpus(docs, top_k=8)
    assert len(kws) == 4
    assert any(
        w in k["keyword"]
        for k in kws[0]
        for w in ("monsoon", "chennai", "rainfall", "flood", "cuddalore")
    )

    clustered = cluster_articles_tfidf(docs, distance_threshold=0.88)
    labels = clustered["labels"]
    # The two monsoon/Chennai articles must group together, separate from ISRO & Parliament
    assert labels[0] == labels[1]
    assert labels[2] != labels[0]
    assert labels[3] != labels[0]


def test_nmf_topics_and_semantic_embedder_english_and_tamil():
    en_docs = [
        "Chennai metro rail phase expansion improves urban transit connectivity.",
        "Coimbatore metro and highway corridor expansion approved by state cabinet.",
        "Reserve Bank keeps policy repo rate steady amid stable inflation.",
        "Stock markets climb as banking and export sectors post quarterly gains.",
    ]
    nmf = NMFTopicModeler(n_topics=2).fit_transform(en_docs)
    assert len(nmf["topics"]) == 2
    assert len(nmf["assignments"]) == 4

    embedder = SemanticEmbedder(use_transformer=False)
    en_sim = embedder.similarity(en_docs)
    assert en_sim.shape == (4, 4)
    assert en_sim[0, 1] > en_sim[0, 2]

    ta_docs = [
        "சென்னை மெட்ரோ ரயில் விரிவாக்கப் பணிகள் வேகமாக நடைபெறுகின்றன.",
        "கோயம்புத்தூர் மெட்ரோ ரயில் திட்டத்திற்கு ஒப்புதல் வழங்கப்பட்டது.",
        "விவசாயிகளுக்கு புதிய நீர்ப்பாசன திட்டம் தொடங்கப்பட்டது.",
    ]
    ta_sim = embedder.similarity(ta_docs, languages=["ta", "ta", "ta"])
    assert ta_sim[0, 1] > ta_sim[0, 2]


def test_sentiment_and_entity_extraction():
    pos = analyze_sentiment("State approves major growth and investment upgrade for Coimbatore railways.")
    neg = analyze_sentiment("Severe flooding and cyclone damage trigger emergency evacuation alert.")
    assert pos["label"] == "Positive"
    assert neg["label"] == "Negative"
    assert 0.5 <= pos["confidence"] <= 0.95

    entities = extract_entities(
        "Chief Minister M. K. Stalin reviewed IMD weather alerts for Tirunelveli and Nagercoil on 08 Dec 2026.",
        district_names=["Tirunelveli", "Kanniyakumari"],
        city_names=["Nagercoil"],
    )
    types = {e["entity_type"] for e in entities}
    assert "GOVT_DEPT" in types
    assert "DISTRICT" in types
    assert "CITY" in types
    assert "DATE" in types


def test_emerging_trends_uses_actual_time_windows_not_historical_volume():
    now = datetime(2026, 12, 8, 12, 0, 0)
    records = [
        # 5 old historical articles from 10 days ago on 'budget' (outside 24h & prior 24h)
        *[
            {
                "id": i,
                "published_at": now - timedelta(days=10),
                "geo_scope": "india",
                "district_slug": None,
                "publisher_name": "Wire A",
                "keywords": ["budget", "parliament"],
            }
            for i in range(1, 6)
        ],
        # 3 fresh articles in last 24h on 'cyclone' with 0 in prior 24h
        *[
            {
                "id": 10 + i,
                "published_at": now - timedelta(hours=i * 2),
                "geo_scope": "tamil_nadu",
                "district_slug": "chennai",
                "publisher_name": f"Pub {i}",
                "keywords": ["cyclone", "monsoon"],
            }
            for i in range(1, 4)
        ],
    ]
    trends = compute_emerging_trends(records, window_label="24h", now=now)
    terms = {t["topic_term"]: t for t in trends}
    assert "budget" not in terms
    assert terms["cyclone"]["is_emerging"] is True
    assert terms["cyclone"]["article_count"] == 3
    assert terms["cyclone"]["previous_count"] == 0
