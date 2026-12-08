"""Cross-publisher story clustering, event timelines, source comparison, and traceable summaries."""

from __future__ import annotations

import hashlib
import re
from datetime import datetime

import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

from app.nlp.preprocessor import TOKEN_RE, clean_html, normalize_for_nlp

NUMBER_RE = re.compile(r"\b\d+(?:[.,]\d+)?%?\b")
BREAKING_TERMS = {
    "cyclone", "flood", "flooding", "red alert", "orange alert", "evacuation",
    "derailment", "landslide", "earthquake", "curfew", "shutdown", "flash flood",
    "heavy rain warning", "emergency", "dam release", "power outage",
}
DEVELOPING_TERMS = {
    "developing", "update", "updates", "talks", "review", "committee", "bill",
    "investigation", "probe", "strike", "protest", "traffic", "diversion", "monsoon",
}


def _unicode_tokenizer(text: str) -> list[str]:
    return TOKEN_RE.findall(text)


def determine_event_status(
    title: str,
    text: str,
    source_count: int,
    is_official: bool,
    published_at: datetime,
    now: datetime,
) -> tuple[str, bool]:
    """Evidence-based event status classification.

    Never labels an article 'breaking' merely because it was newly inserted.
    """
    combined = f"{title} {text}".lower()
    age_hours = max(0.0, (now - published_at).total_seconds() / 3600.0)

    has_breaking_signal = any(term in combined for term in BREAKING_TERMS)
    has_developing_signal = any(term in combined for term in DEVELOPING_TERMS)

    if age_hours > 168:
        return ("archived", False)
    if has_breaking_signal and (source_count >= 2 or is_official) and age_hours <= 24:
        return ("breaking", True)
    if has_breaking_signal and age_hours <= 24:
        return ("developing", True)
    if source_count >= 2 and age_hours <= 48:
        return ("developing", has_breaking_signal or has_developing_signal)
    if has_developing_signal and age_hours <= 36:
        return ("updated", False)
    return ("newly_published", False)


def determine_verification_status(articles: list[dict]) -> tuple[str, str]:
    """Derive transparent verification indicator from actual source evidence."""
    publishers = {a["publisher_name"] for a in articles}
    has_official = any(a.get("is_official_source") for a in articles)

    # Check if different sources cite noticeably divergent numerical figures
    if len(publishers) >= 2:
        num_sets = [set(NUMBER_RE.findall(f"{a['title']} {a.get('excerpt', '')}")) for a in articles]
        non_empty = [s for s in num_sets if s]
        if len(non_empty) >= 2 and len(non_empty[0].symmetric_difference(non_empty[1])) >= 3:
            sentiments = {a.get("sentiment_label", "Neutral") for a in articles}
            if "Positive" in sentiments and "Negative" in sentiments:
                return (
                    "Conflicting reports",
                    "Multiple publishers report divergent numerical figures and tone.",
                )

    if has_official and len(publishers) >= 2:
        return (
            "Official-source statement",
            "Corroborated by an official government/agency feed and independent reporting.",
        )
    if has_official:
        return (
            "Official-source statement",
            "Reported directly by an official government or institutional feed.",
        )
    if len(publishers) >= 2:
        return (
            "Multiple-source coverage",
            f"Covered independently by {len(publishers)} publishers.",
        )
    if any(a.get("is_breaking_candidate") for a in articles):
        return (
            "Awaiting further confirmation",
            "Single non-official report flagged as developing/breaking candidate.",
        )
    return (
        "Single-source report",
        "Reported by one publisher in the current source registry.",
    )


def build_traceable_summary_and_comparison(articles: list[dict]) -> dict:
    """Create an extractive summary where every point is linked to its supporting source."""
    sorted_arts = sorted(articles, key=lambda a: a["published_at"])
    citations: list[dict] = []
    summary_lines: list[str] = []
    seen_sentences: set[str] = set()

    for art in sorted_arts[:4]:
        excerpt = clean_html(art.get("excerpt") or art["title"])
        first_sentence = re.split(r"(?<=[.!?])\s+", excerpt)[0].strip()
        if not first_sentence:
            first_sentence = art["title"]
        norm = first_sentence.lower()
        if norm not in seen_sentences:
            seen_sentences.add(norm)
            summary_lines.append(f"{first_sentence} [Source: {art['publisher_name']}]")
            citations.append(
                {
                    "article_id": art.get("id"),
                    "publisher": art["publisher_name"],
                    "url": art["canonical_url"],
                    "published_at": art["published_at"].isoformat(),
                }
            )

    # Common vs differing comparison
    token_sets = [
        set(normalize_for_nlp(f"{a['title']} {a.get('excerpt', '')}", a.get("language", "en")).split())
        for a in sorted_arts
    ]
    common_facts: list[str] = []
    differing_details: list[str] = []
    if len(token_sets) >= 2:
        shared = set.intersection(*token_sets)
        if shared:
            common_facts.append(
                "Shared focal terms across reports: " + ", ".join(sorted(shared)[:10])
            )
        for art, tset in zip(sorted_arts, token_sets):
            unique_terms = sorted(tset - shared)[:6]
            if unique_terms:
                differing_details.append(
                    f"{art['publisher_name']} highlights: {', '.join(unique_terms)}"
                )
    elif sorted_arts:
        common_facts.append(
            f"Single report from {sorted_arts[0]['publisher_name']}: {sorted_arts[0]['title']}"
        )

    verification_status, evidence_rule = determine_verification_status(sorted_arts)
    return {
        "summary_text": " ".join(summary_lines),
        "citations": citations,
        "common_facts": common_facts,
        "differing_details": differing_details,
        "verification_status": verification_status,
        "evidence_rule": evidence_rule,
    }


def group_articles_into_story_clusters(
    articles: list[dict],
    similarity_threshold: float = 0.28,
    max_hours_gap: float = 72.0,
) -> list[dict]:
    """Group articles covering the same event into story clusters."""
    n = len(articles)
    if n == 0:
        return []

    texts = [
        normalize_for_nlp(f"{a['title']} {a['title']} {a.get('excerpt', '')}", a.get("language", "en"))
        for a in articles
    ]
    if any(t.strip() for t in texts) and n >= 2:
        vectorizer = TfidfVectorizer(tokenizer=_unicode_tokenizer, token_pattern=None, ngram_range=(1, 2))
        mat = vectorizer.fit_transform(texts)
        sim_matrix = cosine_similarity(mat)
    else:
        sim_matrix = np.eye(n)

    assigned = [False] * n
    groups: list[list[tuple[int, float]]] = []

    for i in range(n):
        if assigned[i]:
            continue
        assigned[i] = True
        group = [(i, 1.0)]
        for j in range(i + 1, n):
            if assigned[j]:
                continue
            hours_diff = abs((articles[i]["published_at"] - articles[j]["published_at"]).total_seconds()) / 3600.0
            if hours_diff > max_hours_gap:
                continue
            sim = float(sim_matrix[i, j])
            # Boost when both share exact district & category
            if (
                articles[i].get("district_id")
                and articles[i].get("district_id") == articles[j].get("district_id")
                and articles[i].get("category_slug") == articles[j].get("category_slug")
            ):
                sim += 0.08
            if sim >= similarity_threshold:
                assigned[j] = True
                group.append((j, round(min(1.0, sim), 4)))
        groups.append(group)

    clusters: list[dict] = []
    now = datetime.utcnow()
    for group in groups:
        member_articles = [articles[idx] for idx, _ in group]
        member_articles_sorted = sorted(member_articles, key=lambda x: x["published_at"])
        sim_by_id = {articles[idx].get("id"): score for idx, score in group}

        lead = max(member_articles, key=lambda x: (x.get("is_official_source", False), len(x.get("excerpt", "")), x["published_at"]))
        publishers = sorted({a["publisher_name"] for a in member_articles})
        comparison = build_traceable_summary_and_comparison(member_articles_sorted)
        first_at = member_articles_sorted[0]["published_at"]
        last_at = member_articles_sorted[-1]["published_at"]
        ev_status, _ = determine_event_status(
            lead["title"],
            lead.get("excerpt", ""),
            len(publishers),
            any(a.get("is_official_source") for a in member_articles),
            last_at,
            now,
        )
        key_seed = f"{lead['title'].lower()}|{first_at.strftime('%Y-%m-%d')}"
        cluster_key = hashlib.sha1(key_seed.encode("utf-8")).hexdigest()[:20]

        clusters.append(
            {
                "cluster_key": cluster_key,
                "headline": lead["title"],
                "summary": comparison["summary_text"],
                "primary_category": lead.get("category_slug", "latest"),
                "geo_scope": lead.get("geo_scope", "india"),
                "primary_district_id": lead.get("district_id"),
                "event_status": ev_status,
                "verification_status": comparison["verification_status"],
                "evidence_rule": comparison["evidence_rule"],
                "common_facts": comparison["common_facts"],
                "differing_details": comparison["differing_details"],
                "citations": comparison["citations"],
                "source_count": len(publishers),
                "article_count": len(member_articles),
                "needs_review": any(score < 0.38 for _, score in group if score < 1.0),
                "first_reported_at": first_at,
                "last_updated_at": last_at,
                "members": [
                    {"article": a, "similarity_score": sim_by_id.get(a.get("id"), 1.0)}
                    for a in member_articles_sorted
                ],
            }
        )
    return clusters
