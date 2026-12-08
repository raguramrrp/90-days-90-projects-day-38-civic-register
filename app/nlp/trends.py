"""Time-window emerging topic and trend calculation from real article timestamps."""

from __future__ import annotations

from collections import defaultdict
from datetime import datetime, timedelta

TIME_WINDOWS: dict[str, timedelta] = {
    "15m": timedelta(minutes=15),
    "1h": timedelta(hours=1),
    "6h": timedelta(hours=6),
    "24h": timedelta(hours=24),
    "7d": timedelta(days=7),
    "30d": timedelta(days=30),
}


def compute_emerging_trends(
    article_records: list[dict],
    window_label: str = "24h",
    geo_filter: str = "all",
    now: datetime | None = None,
    limit: int = 15,
) -> list[dict]:
    """Compute trending & emerging topics using actual current vs prior window counts.

    A topic is marked emerging only when its frequency increases relative to the
    preceding baseline window (never solely due to old historical volume).
    """
    delta = TIME_WINDOWS.get(window_label, TIME_WINDOWS["24h"])
    ref_time = now or datetime.utcnow()
    curr_start = ref_time - delta
    prev_start = curr_start - delta

    curr_stats: dict[str, dict] = defaultdict(
        lambda: {"count": 0, "districts": set(), "publishers": set(), "articles": []}
    )
    prev_counts: dict[str, int] = defaultdict(int)

    for rec in article_records:
        if geo_filter != "all":
            if geo_filter.startswith("district:"):
                dist_slug = geo_filter.split(":", 1)[1]
                if rec.get("district_slug") != dist_slug:
                    continue
            elif rec.get("geo_scope") != geo_filter:
                continue

        pub_at: datetime = rec["published_at"]
        keywords: list[str] = rec.get("keywords", [])
        if not keywords:
            continue

        if curr_start <= pub_at <= ref_time:
            for kw in keywords[:5]:
                bucket = curr_stats[kw]
                bucket["count"] += 1
                if rec.get("district_slug"):
                    bucket["districts"].add(rec["district_slug"])
                if rec.get("publisher_name"):
                    bucket["publishers"].add(rec["publisher_name"])
                bucket["articles"].append(rec.get("id"))
        elif prev_start <= pub_at < curr_start:
            for kw in keywords[:5]:
                prev_counts[kw] += 1

    trends: list[dict] = []
    for term, stats in curr_stats.items():
        curr_count = stats["count"]
        prev_count = prev_counts.get(term, 0)
        growth_rate = round((curr_count - prev_count) / max(prev_count, 1), 3)
        is_emerging = curr_count >= 2 and (prev_count == 0 or growth_rate > 0.25)
        trends.append(
            {
                "window_label": window_label,
                "geo_filter": geo_filter,
                "topic_term": term,
                "article_count": curr_count,
                "previous_count": prev_count,
                "growth_rate": growth_rate,
                "geographic_spread": len(stats["districts"]),
                "publisher_count": len(stats["publishers"]),
                "is_emerging": is_emerging,
                "methodology_note": (
                    f"Current {window_label} article count ({curr_count}) vs prior "
                    f"{window_label} window ({prev_count}); growth = (curr - prev) / max(prev, 1)."
                ),
            }
        )

    trends.sort(key=lambda t: (t["is_emerging"], t["growth_rate"], t["article_count"]), reverse=True)
    return trends[:limit]
