"""Text preprocessing, HTML cleanup, language detection, and Tamil-safe tokenization."""

from __future__ import annotations

import html
import re
import unicodedata

from bs4 import BeautifulSoup
from langdetect import DetectorFactory, LangDetectException, detect_langs

DetectorFactory.seed = 42

ENGLISH_STOPWORDS = {
    "a", "an", "and", "are", "as", "at", "be", "been", "being", "by", "for", "from",
    "has", "have", "had", "he", "her", "his", "in", "into", "is", "it", "its", "of",
    "on", "or", "our", "out", "over", "said", "says", "she", "that", "the", "their",
    "them", "there", "these", "they", "this", "to", "under", "up", "was", "were",
    "what", "when", "where", "which", "while", "who", "will", "with", "would", "after",
    "before", "during", "more", "new", "than", "also", "about", "could", "should",
}

TAMIL_STOPWORDS = {
    "மற்றும்", "அவர்", "இது", "இந்த", "என்று", "ஒரு", "உள்ள", "ஆகும்",
    "என", "அந்த", "கொண்டு", "செய்த", "உள்ளது", "பற்றி", "மீது", "வந்து",
    "இருந்து", "அவர்கள்", "என்பது", "போன்ற", "ஆனால்", "அல்லது", "முதல்",
}

TAMIL_CHAR_RE = re.compile(r"[\u0B80-\u0BFF]")
TOKEN_RE = re.compile(r"[\u0B80-\u0BFF]+(?:[\u0B82\u0BBE-\u0BCD\u0BD7]*[\u0B80-\u0BFF]*)*|[a-zA-Z0-9]+")
WHITESPACE_RE = re.compile(r"\s+")
URL_RE = re.compile(r"https?://\S+|www\.\S+")


def clean_html(raw_html: str | None) -> str:
    """Strip HTML markup and decode entities while preserving Tamil and English text."""
    if not raw_html:
        return ""
    soup = BeautifulSoup(raw_html, "lxml")
    for tag in soup(["script", "style", "noscript"]):
        tag.decompose()
    text = soup.get_text(separator=" ")
    text = html.unescape(text)
    text = unicodedata.normalize("NFC", text)
    return WHITESPACE_RE.sub(" ", text).strip()


def detect_language(text: str) -> tuple[str, float]:
    """Detect language reliably; prioritize Tamil script ratio before statistical fallback."""
    cleaned = clean_html(text)
    if not cleaned:
        return ("en", 0.5)

    non_space = re.sub(r"\s+", "", cleaned)
    if non_space:
        tamil_chars = len(TAMIL_CHAR_RE.findall(non_space))
        ratio = tamil_chars / len(non_space)
        if ratio >= 0.15:
            return ("ta", min(0.99, 0.75 + ratio * 0.25))

    if len(cleaned) < 20:
        return ("en", 0.6)

    try:
        candidates = detect_langs(cleaned)
        if candidates:
            top = candidates[0]
            code = top.lang[:2]
            if code in {"en", "ta", "hi"}:
                return (code, round(float(top.prob), 3))
            return (code, round(float(top.prob), 3))
    except LangDetectException:
        pass
    return ("en", 0.55)


def tokenize(text: str, language: str = "en", remove_stopwords: bool = True) -> list[str]:
    """Tokenize cleaned text without corrupting Tamil Unicode grapheme sequences."""
    normalized = unicodedata.normalize("NFC", URL_RE.sub(" ", text))
    raw_tokens = TOKEN_RE.findall(normalized)
    tokens: list[str] = []
    for tok in raw_tokens:
        is_tamil = bool(TAMIL_CHAR_RE.search(tok))
        processed = tok if is_tamil else tok.lower()
        if len(processed) < 2 and not is_tamil:
            continue
        if remove_stopwords:
            if is_tamil and processed in TAMIL_STOPWORDS:
                continue
            if not is_tamil and processed in ENGLISH_STOPWORDS:
                continue
        tokens.append(processed)
    return tokens


def normalize_for_nlp(text: str, language: str | None = None) -> str:
    """Return normalized space-joined tokens while keeping original text separate."""
    cleaned = clean_html(text)
    lang = language or detect_language(cleaned)[0]
    tokens = tokenize(cleaned, language=lang, remove_stopwords=True)
    return " ".join(tokens)


def normalize_title_for_dedup(title: str) -> str:
    """Produce deterministic canonical title string for duplicate comparison."""
    cleaned = clean_html(title).lower()
    cleaned = re.sub(r"[^\w\s\u0B80-\u0BFF]", " ", cleaned)
    return WHITESPACE_RE.sub(" ", cleaned).strip()
