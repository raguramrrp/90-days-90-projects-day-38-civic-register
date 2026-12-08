"""Article-level sentiment analysis (tone indicator with explicit confidence)."""

from __future__ import annotations

from app.nlp.preprocessor import tokenize

POSITIVE_WORDS = {
    "growth", "boost", "improve", "improved", "launches", "launch", "approval", "approved",
    "success", "successful", "relief", "progress", "record", "surplus", "upgrade", "expanded",
    "expand", "gain", "gains", "strong", "positive", "award", "milestone", "benefit", "benefits",
    "restore", "restored", "connectivity", "innovation", "investment", "investments", "rise",
    "வளர்ச்சி", "வெற்றி", "உயர்வு", "மேம்பாடு", "தொடக்கம்", "நன்மை", "உதவி",
}

NEGATIVE_WORDS = {
    "flood", "flooding", "damage", "damaged", "delay", "delayed", "crisis", "crash", "protest",
    "warning", "alert", "disruption", "disrupted", "shortage", "loss", "losses", "decline",
    "accident", "fatal", "death", "deaths", "injured", "cyclone", "drought", "violation",
    "arrest", "fraud", "scam", "shutdown", "outage", "strike", "risk", "severe", "collapse",
    "வெள்ளம்", "சேதம்", "விபத்து", "எச்சரிக்கை", "நெருக்கடி", "தடை", "பற்றாக்குறை",
}


def analyze_sentiment(text: str, language: str = "en") -> dict:
    """Return calibrated Positive/Negative/Neutral tone label and confidence."""
    tokens = tokenize(text, language=language, remove_stopwords=False)
    if not tokens:
        return {"label": "Neutral", "confidence": 0.55, "polarity_score": 0.0}

    pos_hits = sum(1 for tok in tokens if tok in POSITIVE_WORDS)
    neg_hits = sum(1 for tok in tokens if tok in NEGATIVE_WORDS)
    total_hits = pos_hits + neg_hits

    if total_hits == 0:
        return {"label": "Neutral", "confidence": 0.72, "polarity_score": 0.0}

    raw_polarity = (pos_hits - neg_hits) / max(total_hits, 1)
    strength = min(1.0, total_hits / max(len(tokens) * 0.15, 3.0))

    if raw_polarity >= 0.2:
        label = "Positive"
    elif raw_polarity <= -0.2:
        label = "Negative"
    else:
        label = "Neutral"

    confidence = round(min(0.95, 0.54 + abs(raw_polarity) * 0.25 + strength * 0.16), 3)
    return {
        "label": label,
        "confidence": confidence,
        "polarity_score": round(raw_polarity, 3),
    }
