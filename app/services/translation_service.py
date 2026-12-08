"""Cached English-to-Tamil translation service for cross-lingual reading."""

from __future__ import annotations

import httpx
from sqlalchemy.orm import Session

from app.config import get_settings
from app.database.models import ArticleTranslation


def translate_text_en_to_ta(text: str, timeout: float = 3.0) -> str | None:
    """Translate short English news text into Tamil; returns None if offline or unavailable."""
    cleaned = (text or "").strip()
    if not cleaned:
        return None
    if get_settings().app_env == "test":
        return None
    try:
        resp = httpx.get(
            "https://translate.googleapis.com/translate_a/single",
            params={"client": "gtx", "sl": "en", "tl": "ta", "dt": "t", "q": cleaned[:900]},
            timeout=timeout,
        )
        if resp.status_code != 200:
            return None
        data = resp.json()
        if not isinstance(data, list) or not data or not isinstance(data[0], list):
            return None
        translated = "".join(seg[0] for seg in data[0] if isinstance(seg, list) and seg and seg[0])
        return translated.strip() or None
    except Exception:
        return None


def localize_article_cards(db: Session, cards: list[dict], ui_lang: str = "en", max_live_translate: int = 12) -> list[dict]:
    """Translate English article titles/excerpts into Tamil (and cache in DB) when ui_lang == 'ta'."""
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
