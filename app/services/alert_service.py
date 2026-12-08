"""Alert matching, deduplicated notifications, and user subscription preferences."""

from __future__ import annotations

from datetime import datetime

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.database.models import (
    Article,
    ArticleLocation,
    ClusterArticle,
    District,
    Notification,
    StoryCluster,
    User,
    UserPreference,
    UserSubscription,
)


def _in_quiet_hours(pref: UserPreference | None, now: datetime) -> bool:
    """Check whether current local HH:MM falls inside quiet hours."""
    if not pref or not pref.quiet_hours_start or not pref.quiet_hours_end:
        return False
    hhmm = now.strftime("%H:%M")
    start = pref.quiet_hours_start
    end = pref.quiet_hours_end
    if start <= end:
        return start <= hhmm <= end
    return hhmm >= start or hhmm <= end


def dispatch_alerts_for_articles(db: Session, article_ids: list[int], now: datetime | None = None) -> int:
    """Generate deduplicated notifications for subscribed users when matching articles arrive."""
    if not article_ids:
        return 0
    ref_now = now or datetime.utcnow()
    created_count = 0

    users = db.query(User).filter(User.is_active.is_(True)).all()
    if not users:
        return 0

    articles = db.query(Article).filter(Article.id.in_(article_ids)).all()
    districts_by_id = {d.id: d for d in db.query(District).all()}

    for user in users:
        subs = db.query(UserSubscription).filter_by(user_id=user.id, is_active=True).all()
        if not subs:
            continue
        if _in_quiet_hours(user.preferences, ref_now):
            continue

        for art in articles:
            matched = False
            loc_links = db.query(ArticleLocation).filter_by(article_id=art.id).all()
            art_district_slugs = {
                districts_by_id[link.district_id].slug
                for link in loc_links
                if link.district_id in districts_by_id
            }
            cat_slug = art.category.slug if art.category else ""
            text_lower = f"{art.title} {art.summary_excerpt}".lower()

            for sub in subs:
                val = sub.target_value.lower()
                if sub.subscription_type == "district" and val in art_district_slugs:
                    matched = True
                elif sub.subscription_type == "category" and val == cat_slug:
                    matched = True
                elif sub.subscription_type == "keyword" and val in text_lower:
                    matched = True
                elif sub.subscription_type == "developing_story" and art.event_status in ("developing", "breaking"):
                    matched = True
                elif sub.subscription_type in ("city", "topic") and val in text_lower:
                    matched = True
                if matched:
                    break

            if not matched:
                continue

            ca = db.query(ClusterArticle).filter_by(article_id=art.id).first()
            cluster_id = ca.cluster_id if ca else None

            # Deduplicate per user + story cluster
            if cluster_id is not None:
                existing = (
                    db.query(Notification.id)
                    .filter_by(user_id=user.id, cluster_id=cluster_id, channel="in_app")
                    .first()
                )
                if existing:
                    continue

            notif = Notification(
                user_id=user.id,
                cluster_id=cluster_id,
                article_id=art.id,
                title=art.title[:280],
                message=f"{art.publisher_name} • {art.event_status.replace('_', ' ').title()}",
                channel="in_app",
            )
            try:
                with db.begin_nested():
                    db.add(notif)
                    db.flush()
                created_count += 1
            except IntegrityError:
                pass

    db.commit()
    return created_count
