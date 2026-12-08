"""URL canonicalization and multi-stage duplicate article detection."""

from __future__ import annotations

import hashlib
from datetime import datetime, timedelta
from difflib import SequenceMatcher
from urllib.parse import parse_qsl, urlencode, urlparse, urlunparse

from sqlalchemy.orm import Session

from app.database.models import Article
from app.nlp.preprocessor import normalize_title_for_dedup

TRACKING_PARAMS = {
    "utm_source", "utm_medium", "utm_campaign", "utm_term", "utm_content",
    "fbclid", "gclid", "mc_cid", "mc_eid", "ref", "source",
}


def canonicalize_url(raw_url: str) -> str:
    """Normalize article URL by removing tracking query params and fragments."""
    raw = (raw_url or "").strip()
    if not raw:
        return ""
    parsed = urlparse(raw)
    query_pairs = [
        (k, v)
        for k, v in parse_qsl(parsed.query, keep_blank_values=False)
        if k.lower() not in TRACKING_PARAMS
    ]
    clean_path = parsed.path.rstrip("/") or "/"
    return urlunparse(
        (
            parsed.scheme.lower() or "https",
            parsed.netloc.lower(),
            clean_path,
            "",
            urlencode(query_pairs),
            "",
        )
    )


def compute_title_hash(title: str) -> tuple[str, str]:
    """Return normalized title and its SHA-256 hex digest."""
    norm = normalize_title_for_dedup(title)
    digest = hashlib.sha256(norm.encode("utf-8")).hexdigest()
    return norm, digest


def is_duplicate_article(
    db: Session,
    canonical_url: str,
    title_hash: str,
    normalized_title: str,
    published_at: datetime,
    similarity_cutoff: float = 0.90,
) -> bool:
    """Check canonical URL, exact title hash, and near-identical title within 48h."""
    if db.query(Article.id).filter(Article.canonical_url == canonical_url).first():
        return True

    window_start = published_at - timedelta(hours=48)
    window_end = published_at + timedelta(hours=48)

    if (
        db.query(Article.id)
        .filter(
            Article.title_hash == title_hash,
            Article.published_at >= window_start,
            Article.published_at <= window_end,
        )
        .first()
    ):
        return True

    recent_titles = (
        db.query(Article.normalized_title)
        .filter(Article.published_at >= window_start, Article.published_at <= window_end)
        .limit(200)
        .all()
    )
    for (existing_title,) in recent_titles:
        if SequenceMatcher(None, normalized_title, existing_title).ratio() >= similarity_cutoff:
            return True

    return False
