"""Rule-based editorial category classifier using whole-word boundaries."""

from __future__ import annotations

import re

CATEGORY_KEYWORDS: dict[str, tuple[str, ...]] = {
    "weather": ("monsoon", "rain", "rainfall", "imd", "cyclone", "flood", "flooding", "reservoir", "dam", "weather", "heatwave", "மழை", "வெள்ளம்", "புயல்", "வானிலை"),
    "education": ("school", "schools", "university", "universities", "exam", "exams", "neet", "cbse", "college", "students", "education", "ugc", "scholarship", "பள்ளி", "கல்லூரி", "தேர்வு", "கல்வி", "மாணவர்கள்"),
    "business": ("market", "markets", "sensex", "nifty", "rbi", "gdp", "imf", "inflation", "exports", "startup", "investment", "economy", "banking", "bank", "வணிகம்", "பொருளாதாரம்", "வங்கி", "பங்குச்சந்தை"),
    "sports": ("cricket", "chess", "olympic", "football", "hockey", "badminton", "tennis", "tournament", "match", "ipl", "athlete", "கிரிக்கெட்", "விளையாட்டு", "போட்டி"),
    "technology": ("isro", "satellite", "ai", "artificial intelligence", "openai", "cyber", "software", "semiconductor", "spacecraft", "digital", "robot", "tech", "தொழில்நுட்பம்", "செயற்கைக்கோள்"),
    "transport": ("railway", "railways", "train", "metro", "airport", "flight", "bus", "highway", "traffic", "port", "corridor", "ரயில்", "மெட்ரோ", "பேருந்து", "விமானம்"),
    "infrastructure": ("infrastructure", "power", "tangedco", "bridge", "water supply", "substation", "housing", "flyover", "pipeline", "corporation", "civic", "குடிநீர்", "மின்சாரம்", "பாலம்"),
    "public-safety": ("police", "fire", "rescue", "evacuation", "public safety", "road safety", "fire safety", "accident", "alert", "disaster", "ndrf", "advisory", "காவல்துறை", "எச்சரிக்கை", "விபத்து"),
    "environment": ("forest", "wildlife", "climate", "pollution", "river", "wetland", "solar", "renewable", "ecology", "சுற்றுச்சூழல்", "காடு", "நதி"),
    "politics": ("parliament", "assembly", "minister", "bill", "cabinet", "election", "policy", "chief minister", "prime minister", "supreme court", "high court", "அரசியல்", "தேர்தல்", "நாடாளுமன்றம்", "சட்டமன்றம்", "அமைச்சர்"),
}

_COMPILED_PATTERNS: dict[str, list[re.Pattern[str]]] = {
    cat: [re.compile(rf"\b{re.escape(kw)}\b", re.IGNORECASE) for kw in kws]
    for cat, kws in CATEGORY_KEYWORDS.items()
}


def classify_article_category(
    title: str,
    text: str,
    source_category_hint: str = "latest",
    geo_scope: str = "india",
) -> str:
    """Assign the strongest matching editorial category slug using word boundaries."""
    combined = f"{title} {text}"
    best_cat = None
    best_hits = 0

    for cat_slug, patterns in _COMPILED_PATTERNS.items():
        hits = sum(1 for pat in patterns if pat.search(combined))
        if hits > best_hits:
            best_hits = hits
            best_cat = cat_slug

    if best_cat and best_hits >= 1:
        return best_cat
    if source_category_hint and source_category_hint != "latest":
        return source_category_hint
    if geo_scope == "tamil_nadu":
        return "tamil-nadu"
    if geo_scope == "world":
        return "world"
    return "india"
