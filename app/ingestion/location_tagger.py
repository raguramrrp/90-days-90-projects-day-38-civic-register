"""Grounded geographic location resolution without guesswork."""

from __future__ import annotations

import re

from sqlalchemy.orm import Session

from app.database.models import City, District, Location


def resolve_article_locations(
    db: Session,
    title: str,
    text: str,
    source_geo_scope: str,
    source_district_hint: str | None = None,
) -> dict:
    """Resolve grounded locations for an article.

    Distinguishes:
    - confirmed: Explicit city or district match in article headline/text
    - inferred_district: Source itself is dedicated to a single district (e.g. Chennai feed)
    - state_level: Explicitly mentions Tamil Nadu without a specific district
    - unknown: No grounded local location matched (kept off precise district map)
    """
    combined = f"{title} {text}"
    lowered = combined.lower()

    districts = db.query(District).all()
    cities = db.query(City).all()
    locations_by_slug = {loc.slug: loc for loc in db.query(Location).all()}

    # 1. Check explicit city match first (excluding city names identical to district unless unambiguous)
    for city in cities:
        terms = [city.name] + list(city.aliases or [])
        for term in terms:
            if re.search(rf"\b{re.escape(term)}\b", combined, re.IGNORECASE):
                loc = locations_by_slug.get(f"city-{city.slug}")
                if loc:
                    return {
                        "location_id": loc.id,
                        "district_id": city.district_id,
                        "city_id": city.id,
                        "precision_level": "confirmed",
                        "confidence": 0.95,
                        "matched_term": term,
                        "geo_scope": "tamil_nadu",
                    }

    # 2. Check explicit district name, official alias, or Tamil script name
    for dist in districts:
        terms = [dist.name] + list(dist.aliases or [])
        for term in terms:
            if re.search(rf"\b{re.escape(term)}\b", combined, re.IGNORECASE):
                loc = locations_by_slug.get(f"district-{dist.slug}")
                if loc:
                    return {
                        "location_id": loc.id,
                        "district_id": dist.id,
                        "city_id": None,
                        "precision_level": "confirmed",
                        "confidence": 0.90,
                        "matched_term": term,
                        "geo_scope": "tamil_nadu",
                    }
        if dist.tamil_name and len(dist.tamil_name) >= 3:
            # Match Tamil district name stem (handles inflections like சென்னையில், மதுரையில்)
            stem = dist.tamil_name[:-1] if dist.tamil_name.endswith("்") else dist.tamil_name
            if dist.tamil_name in combined or (len(stem) >= 4 and stem in combined):
                loc = locations_by_slug.get(f"district-{dist.slug}")
                if loc:
                    return {
                        "location_id": loc.id,
                        "district_id": dist.id,
                        "city_id": None,
                        "precision_level": "confirmed",
                        "confidence": 0.90,
                        "matched_term": dist.tamil_name,
                        "geo_scope": "tamil_nadu",
                    }

    # 3. Check source-level district hint (e.g. dedicated city edition RSS)
    if source_district_hint:
        dist = db.query(District).filter_by(slug=source_district_hint).first()
        if dist:
            loc = locations_by_slug.get(f"district-{dist.slug}")
            if loc:
                return {
                    "location_id": loc.id,
                    "district_id": dist.id,
                    "city_id": None,
                    "precision_level": "inferred_district",
                    "confidence": 0.78,
                    "matched_term": f"source:{dist.name}",
                    "geo_scope": "tamil_nadu",
                }

    # 4. State-level Tamil Nadu match
    if "tamil nadu" in lowered or "தமிழ்நாடு" in combined or "தமிழக" in combined or source_geo_scope == "tamil_nadu":
        loc = locations_by_slug.get("state-tamil-nadu")
        if loc:
            return {
                "location_id": loc.id,
                "district_id": None,
                "city_id": None,
                "precision_level": "state_level",
                "confidence": 0.85,
                "matched_term": "Tamil Nadu",
                "geo_scope": "tamil_nadu",
            }

    # 5. National Indian cities or global hubs
    for slug, loc in locations_by_slug.items():
        if slug.startswith(("india-", "world-")):
            if re.search(rf"\b{re.escape(loc.name)}\b", combined, re.IGNORECASE):
                scope = "india" if slug.startswith("india-") else "world"
                return {
                    "location_id": loc.id,
                    "district_id": None,
                    "city_id": None,
                    "precision_level": "confirmed",
                    "confidence": 0.88,
                    "matched_term": loc.name,
                    "geo_scope": scope,
                }

    # 6. Unknown precise location (never invent coordinates)
    return {
        "location_id": None,
        "district_id": None,
        "city_id": None,
        "precision_level": "unknown",
        "confidence": 0.0,
        "matched_term": None,
        "geo_scope": source_geo_scope or "india",
    }
