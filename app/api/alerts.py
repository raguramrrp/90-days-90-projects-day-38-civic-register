"""User alert subscriptions and notifications endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.database.models import Notification, User, UserSubscription
from app.database.session import get_db
from app.services.auth_service import require_user

router = APIRouter(prefix="/api/alerts", tags=["alerts"])


class SubscriptionRequest(BaseModel):
    subscription_type: str  # district | city | topic | keyword | category | developing_story
    target_value: str


@router.get("/subscriptions")
def list_subscriptions(db: Session = Depends(get_db), user: User = Depends(require_user)) -> dict:
    subs = db.query(UserSubscription).filter_by(user_id=user.id).order_by(UserSubscription.created_at.desc()).all()
    return {
        "subscriptions": [
            {
                "id": s.id,
                "subscription_type": s.subscription_type,
                "target_value": s.target_value,
                "is_active": s.is_active,
            }
            for s in subs
        ]
    }


@router.post("/subscriptions")
def create_subscription(
    payload: SubscriptionRequest,
    db: Session = Depends(get_db),
    user: User = Depends(require_user),
) -> dict:
    allowed = {"district", "city", "topic", "keyword", "category", "developing_story"}
    if payload.subscription_type not in allowed:
        raise HTTPException(status_code=400, detail="Unsupported subscription type.")
    target = payload.target_value.strip()
    if not target:
        raise HTTPException(status_code=400, detail="Subscription target cannot be empty.")

    existing = (
        db.query(UserSubscription)
        .filter_by(user_id=user.id, subscription_type=payload.subscription_type, target_value=target)
        .first()
    )
    if existing:
        existing.is_active = True
        db.commit()
        return {"id": existing.id, "subscription_type": existing.subscription_type, "target_value": existing.target_value}

    sub = UserSubscription(user_id=user.id, subscription_type=payload.subscription_type, target_value=target)
    db.add(sub)
    db.commit()
    db.refresh(sub)
    return {"id": sub.id, "subscription_type": sub.subscription_type, "target_value": sub.target_value}


@router.delete("/subscriptions/{sub_id}")
def delete_subscription(sub_id: int, db: Session = Depends(get_db), user: User = Depends(require_user)) -> dict:
    sub = db.query(UserSubscription).filter_by(id=sub_id, user_id=user.id).first()
    if not sub:
        raise HTTPException(status_code=404, detail="Subscription not found.")
    db.delete(sub)
    db.commit()
    return {"status": "deleted"}


@router.get("/notifications")
def list_notifications(db: Session = Depends(get_db), user: User = Depends(require_user)) -> dict:
    items = (
        db.query(Notification)
        .filter_by(user_id=user.id)
        .order_by(Notification.created_at.desc())
        .limit(40)
        .all()
    )
    return {
        "unread_count": sum(1 for n in items if not n.is_read),
        "notifications": [
            {
                "id": n.id,
                "title": n.title,
                "message": n.message,
                "article_id": n.article_id,
                "cluster_id": n.cluster_id,
                "is_read": n.is_read,
                "created_at": n.created_at.strftime("%b %d, %H:%M"),
            }
            for n in items
        ],
    }


@router.post("/notifications/{notif_id}/read")
def mark_notification_read(notif_id: int, db: Session = Depends(get_db), user: User = Depends(require_user)) -> dict:
    notif = db.query(Notification).filter_by(id=notif_id, user_id=user.id).first()
    if not notif:
        raise HTTPException(status_code=404, detail="Notification not found.")
    notif.is_read = True
    db.commit()
    return {"status": "ok"}
