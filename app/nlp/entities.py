"""Named entity extraction for People, Organizations, Govt Departments, Locations, Dates & Events."""

from __future__ import annotations

import re

GOVT_DEPARTMENTS = [
    "India Meteorological Department", "IMD", "ISRO", "Reserve Bank of India", "RBI",
    "Supreme Court", "Madras High Court", "Parliament", "Lok Sabha", "Rajya Sabha",
    "Tamil Nadu Assembly", "TANGEDCO", "TNSTC", "CMRL", "Chennai Metro",
    "Public Works Department", "PWD", "Highways Department", "Health Department",
    "School Education Department", "Election Commission", "NITI Aayog", "SEBI",
    "Ministry of Home Affairs", "Ministry of Finance", "Ministry of Railways",
    "Ministry of Education", "United Nations", "UNESCO", "WHO", "IMF", "World Bank",
]

EVENT_PATTERNS = [
    "northeast monsoon", "southwest monsoon", "annual festival", "assembly session",
    "budget session", "general election", "parliament session", "climate summit",
    "board examination", "reservoir release", "flood warning", "cyclone warning",
    "space mission", "monetary policy", "investment summit",
]

DATE_RE = re.compile(
    r"\b(?:\d{1,2}\s+(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\s+\d{4}"
    r"|(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\s+\d{1,2},?\s+\d{4}"
    r"|\d{4}-\d{2}-\d{2})\b",
    re.IGNORECASE,
)

ORG_SUFFIX_RE = re.compile(
    r"\b([A-Z][A-Za-z&]+(?:\s+[A-Z][A-Za-z&]+){0,3}\s+"
    r"(?:Corporation|Board|Authority|University|Institute|Commission|Bank|Limited|Ltd|Council|Agency|Mission))\b"
)

PERSON_TITLE_RE = re.compile(
    r"\b(?:Chief Minister|Prime Minister|Minister|Governor|President|Secretary|Collector|Commissioner|Justice|Dr\.|Mr\.|Ms\.)\s+"
    r"([A-Z][a-z]+(?:\s+[A-Z]\.?|\s+[A-Z][a-z]+){0,2})\b"
)


def extract_entities(
    text: str,
    district_names: list[str] | None = None,
    city_names: list[str] | None = None,
) -> list[dict]:
    """Extract grounded named entities from article text."""
    if not text:
        return []

    found: dict[tuple[str, str], dict] = {}
    lowered = text.lower()

    def _add(name: str, entity_type: str, count: int = 1) -> None:
        clean_name = name.strip(" .,;:\"'")
        if len(clean_name) < 2:
            return
        key = (clean_name.lower(), entity_type)
        if key in found:
            found[key]["mentions"] += count
        else:
            found[key] = {
                "name": clean_name,
                "normalized_name": clean_name.lower(),
                "entity_type": entity_type,
                "mentions": count,
            }

    for dept in GOVT_DEPARTMENTS:
        if re.search(rf"\b{re.escape(dept)}\b", text, re.IGNORECASE):
            _add(dept, "GOVT_DEPT")

    for dist in district_names or []:
        if re.search(rf"\b{re.escape(dist)}\b", text, re.IGNORECASE):
            _add(dist, "DISTRICT")

    for city in city_names or []:
        if re.search(rf"\b{re.escape(city)}\b", text, re.IGNORECASE):
            _add(city, "CITY")

    for evt in EVENT_PATTERNS:
        if evt in lowered:
            _add(evt.title(), "EVENT")

    for m in DATE_RE.finditer(text):
        _add(m.group(0), "DATE")

    for m in ORG_SUFFIX_RE.finditer(text):
        _add(m.group(1), "ORG")

    for m in PERSON_TITLE_RE.finditer(text):
        _add(m.group(1), "PERSON")

    return list(found.values())
