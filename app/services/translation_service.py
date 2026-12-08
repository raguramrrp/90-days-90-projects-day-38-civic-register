"""Configurable translation service with official API support and safe offline fallback."""

from __future__ import annotations

import os

import httpx
from sqlalchemy.orm import Session

from app.config import get_settings
from app.database.models import ArticleTranslation


def translate_text_en_to_ta(text: str, timeout: float = 4.0) -> str | None:
    """Translate English news text to Tamil using a configured LibreTranslate endpoint.

    Uses only an explicitly configured LIBRETRANSLATE_URL (e.g. a self-hosted or
    licensed LibreTranslate instance). Returns None gracefully when unconfigured
    or in test mode so no undocumented third-party endpoints are called.
    """
    cleaned = (text or "").strip()
    if not cleaned or get_settings().app_env == "test":
        return None

    endpoint = os.getenv("LIBRETRANSLATE_URL", "").strip()
    if not endpoint:
        return None

    payload = {
        "q": cleaned[:900],
        "source": "en",
        "target": "ta",
        "format": "text",
    }
    api_key = os.getenv("LIBRETRANSLATE_API_KEY", "").strip()
    if api_key:
        payload["api_key"] = api_key

    try:
        resp = httpx.post(f"{endpoint.rstrip('/')}/translate", json=payload, timeout=timeout)
        if resp.status_code != 200:
            return None
        translated = (resp.json().get("translatedText") or "").strip()
        return translated or None
    except Exception:
        return None


def localize_article_cards(db: Session, cards: list[dict], ui_lang: str = "en", max_live_translate: int = 12) -> list[dict]:
    """Apply cached or configured-API Tamil translations when ui_lang == 'ta'."""
    if ui_lang != "ta" or not cards:
        return cards

    en_ids = [c["id"] for c in cards if c.get("language") == "en" and c.get("id")]
    if not en_ids:
        return cards

    cached = {
        row.article_id: row
        for row in db.query(ArticleTranslation)
        .filter(ArticleTranslation.article_id.in_(en_ids), ArticleTranslation.target_lang == "ta")
        .all()
    }

    live_count = 0
    created_any = False
    for card in cards:
        if card.get("language") != "en":
            continue
        aid = card.get("id")
        if not aid:
            continue

        row = cached.get(aid)
        if not row and live_count < max_live_translate:
            tr_title = translate_text_en_to_ta(card["title"])
            if tr_title:
                tr_excerpt = translate_text_en_to_ta(card.get("excerpt") or "") if card.get("excerpt") else ""
                row = ArticleTranslation(
                    article_id=aid,
                    target_lang="ta",
                    translated_title=tr_title[:600],
                    translated_excerpt=tr_excerpt or "",
                    provider="libretranslate",
                )
                db.add(row)
                cached[aid] = row
                created_any = True
                live_count += 1

        if row:
            card["original_title"] = card["title"]
            card["title"] = row.translated_title
            if row.translated_excerpt:
                card["excerpt"] = row.translated_excerpt
            card["is_translated"] = True

    if created_any:
        try:
            db.commit()
        except Exception:
            db.rollback()

    return cards
