"""Permitted RSS/Atom feed fetcher with timeouts, retries, and clean metadata parsing."""

from __future__ import annotations

import os
import re
import time
from dataclasses import dataclass, field
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime

import feedparser
import httpx
from bs4 import BeautifulSoup
from dateutil import parser as dateutil_parser

from app.config import get_settings
from app.nlp.preprocessor import clean_html


@dataclass
class FetchedFeedItem:
    title: str
    url: str
    excerpt: str
    raw_text: str
    publisher_name: str
    author: str | None
    published_at: datetime
    image_url: str | None = None


@dataclass
class FeedFetchResult:
    status: str  # ok | not_modified | unconfigured | error
    items: list[FetchedFeedItem] = field(default_factory=list)
    etag: str | None = None
    last_modified: str | None = None
    error_message: str | None = None


def _parse_timestamp(entry: dict) -> datetime:
    """Extract and normalize publication timestamp to UTC naive datetime."""
    for key in ("published_parsed", "updated_parsed"):
        st = entry.get(key)
        if st:
            try:
                dt = datetime(*st[:6], tzinfo=timezone.utc)
                return dt.replace(tzinfo=None)
            except Exception:
                pass
    for key in ("published", "updated"):
        raw = entry.get(key)
        if raw:
            try:
                dt = parsedate_to_datetime(raw)
                if dt.tzinfo is not None:
                    dt = dt.astimezone(timezone.utc).replace(tzinfo=None)
                return dt
            except Exception:
                try:
                    dt = dateutil_parser.parse(raw)
                    if dt.tzinfo is not None:
                        dt = dt.astimezone(timezone.utc).replace(tzinfo=None)
                    return dt
                except Exception:
                    pass
    return datetime.utcnow()


def _extract_image_url(entry: dict) -> str | None:
    """Extract media image URL if supplied by RSS/Atom feed."""
    for media in entry.get("media_content", []) or []:
        url = media.get("url")
        if url and (not media.get("type") or "image" in str(media.get("type"))):
            return str(url)
    for thumb in entry.get("media_thumbnail", []) or []:
        if thumb.get("url"):
            return str(thumb["url"])
    for enc in entry.get("enclosures", []) or []:
        if "image" in str(enc.get("type", "")) and enc.get("href"):
            return str(enc["href"])
    summary_html = entry.get("summary") or entry.get("description") or ""
    if "<img" in summary_html.lower():
        soup = BeautifulSoup(summary_html, "lxml")
        img = soup.find("img")
        if img and img.get("src"):
            src = str(img["src"])
            if src.startswith("http"):
                return src
    return None


def parse_feed_xml(xml_content: str, publisher_name: str, allow_full_excerpt: bool = False) -> list[FetchedFeedItem]:
    """Parse RSS/Atom XML payload safely without executing untrusted content."""
    parsed = feedparser.parse(xml_content)
    feed_title = clean_html(parsed.feed.get("title")) if getattr(parsed, "feed", None) else ""
    items: list[FetchedFeedItem] = []

    for entry in getattr(parsed, "entries", []):
        title = clean_html(entry.get("title", ""))
        link = str(entry.get("link", "")).strip()
        if not title or not link:
            continue

        raw_desc = entry.get("summary") or entry.get("description") or ""
        if not raw_desc and entry.get("content"):
            raw_desc = entry["content"][0].get("value", "")
        cleaned_desc = clean_html(raw_desc)
        excerpt = cleaned_desc if allow_full_excerpt else cleaned_desc[:420]
        author = clean_html(entry.get("author", "")) or None

        items.append(
            FetchedFeedItem(
                title=title,
                url=link,
                excerpt=excerpt,
                raw_text=cleaned_desc,
                publisher_name=publisher_name or feed_title or "Publisher",
                author=author,
                published_at=_parse_timestamp(entry),
                image_url=_extract_image_url(entry),
            )
        )
    return items


def fetch_rss_source(
    feed_url: str,
    publisher_name: str,
    etag: str | None = None,
    last_modified: str | None = None,
    requires_credential: bool = False,
    credential_env_var: str | None = None,
    allow_full_excerpt: bool = False,
    max_retries: int = 2,
    client: httpx.Client | None = None,
) -> FeedFetchResult:
    """Fetch a permitted RSS/Atom source with timeout, retries, and conditional GET."""
    settings = get_settings()

    if requires_credential:
        env_val = os.getenv(credential_env_var or "", "").strip()
        if not env_val:
            return FeedFetchResult(
                status="unconfigured",
                error_message=f"Credential {credential_env_var or 'API_KEY'} is not configured.",
            )

    headers = {"User-Agent": settings.ingestion_user_agent, "Accept": "application/rss+xml, application/atom+xml, application/xml, text/xml"}
    if etag:
        headers["If-None-Match"] = etag
    if last_modified:
        headers["If-Modified-Since"] = last_modified

    last_err: str | None = None
    owns_client = client is None
    http_client = client or httpx.Client(timeout=settings.ingestion_request_timeout_seconds, follow_redirects=True)

    try:
        for attempt in range(max_retries + 1):
            try:
                resp = http_client.get(feed_url, headers=headers)
                if resp.status_code == 304:
                    return FeedFetchResult(status="not_modified", etag=etag, last_modified=last_modified)
                if resp.status_code in (401, 403, 429):
                    return FeedFetchResult(
                        status="error",
                        error_message=f"Access restricted or rate-limited by source (HTTP {resp.status_code}).",
                    )
                if resp.status_code >= 500:
                    last_err = f"Upstream HTTP {resp.status_code}"
                    if attempt < max_retries:
                        time.sleep(0.5 * (attempt + 1))
                        continue
                    return FeedFetchResult(status="error", error_message=last_err)
                resp.raise_for_status()

                items = parse_feed_xml(resp.text, publisher_name=publisher_name, allow_full_excerpt=allow_full_excerpt)
                return FeedFetchResult(
                    status="ok",
                    items=items,
                    etag=resp.headers.get("ETag"),
                    last_modified=resp.headers.get("Last-Modified"),
                )
            except (httpx.TimeoutException, httpx.TransportError) as exc:
                last_err = str(exc)
                if attempt < max_retries:
                    time.sleep(0.5 * (attempt + 1))
                    continue
                return FeedFetchResult(status="error", error_message=last_err)
            except Exception as exc:
                return FeedFetchResult(status="error", error_message=str(exc))
    finally:
        if owns_client:
            http_client.close()

    return FeedFetchResult(status="error", error_message=last_err or "Unknown feed fetch error")
