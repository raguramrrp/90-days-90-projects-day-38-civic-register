"""Authentication and reader profile preference endpoints."""

from __future__ import annotations

import re
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Response
from pydantic import BaseModel, field_validator
from sqlalchemy.orm import Session

from app.database.models import District, User, UserPreference
from app.database.session import get_db
from app.services.auth_service import (
    SESSION_COOKIE_NAME,
    create_session_token,
    get_current_user,
    register_user,
    require_user,
    verify_password,
)

router = APIRouter(prefix="/api", tags=["auth"])


_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


class LoginRequest(BaseModel):
    email: str
    password: str

    @field_validator("email")
    @classmethod
    def validate_email(cls, v: str) -> str:
        val = v.strip().lower()
        if not _EMAIL_RE.match(val):
            raise ValueError("Invalid email address.")
        return val


class RegisterRequest(BaseModel):
    email: str
    full_name: str
    password: str

    @field_validator("email")
    @classmethod
    def validate_email(cls, v: str) -> str:
        val = v.strip().lower()
        if not _EMAIL_RE.match(val):
            raise ValueError("Invalid email address.")
        return val


class PreferencesRequest(BaseModel):
    default_district_slug: str | None = None
    preferred_language: str = "all"
    alert_frequency: str = "immediate"
    quiet_hours_start: str = "23:00"
    quiet_hours_end: str = "06:00"
    browser_notifications_enabled: bool = False
    email_notifications_enabled: bool = False


@router.post("/auth/login")
def login(payload: LoginRequest, response: Response, db: Session = Depends(get_db)) -> dict:
    """Authenticate user and issue an HTTP-only signed session cookie."""
    user = db.query(User).filter_by(email=payload.email.strip().lower()).first()
    if not user or not verify_password(payload.password, user.password_hash):
        raise HTTPException(status_code=401, detail="Invalid email or password.")
    if not user.is_active:
        raise HTTPException(status_code=403, detail="Account is disabled.")

    user.last_login_at = datetime.utcnow()
    db.commit()

    token = create_session_token(user)
    response.set_cookie(
        key=SESSION_COOKIE_NAME,
        value=token,
        httponly=True,
        samesite="lax",
        max_age=86400,
    )
    return {
        "status": "ok",
        "user": {
            "id": user.id,
            "email": user.email,
            "full_name": user.full_name,
            "role": user.role.name if user.role else "reader",
        },
    }


@router.post("/auth/register")
def register(payload: RegisterRequest, response: Response, db: Session = Depends(get_db)) -> dict:
    """Register a reader account and sign them in."""
    if len(payload.password) < 8:
        raise HTTPException(status_code=400, detail="Password must be at least 8 characters.")
    try:
        user = register_user(db, payload.email, payload.full_name, payload.password)
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc

    token = create_session_token(user)
    response.set_cookie(key=SESSION_COOKIE_NAME, value=token, httponly=True, samesite="lax", max_age=86400)
    return {
        "status": "ok",
        "user": {"id": user.id, "email": user.email, "full_name": user.full_name, "role": "reader"},
    }


@router.post("/auth/logout")
def logout(response: Response) -> dict:
    """Clear the active authentication cookie."""
    response.delete_cookie(SESSION_COOKIE_NAME)
    return {"status": "ok"}


@router.get("/auth/me")
def get_me(user: User | None = Depends(get_current_user)) -> dict:
    """Return active user session summary."""
    if not user:
        return {"authenticated": False, "user": None}
    return {
        "authenticated": True,
        "user": {
            "id": user.id,
            "email": user.email,
            "full_name": user.full_name,
            "role": user.role.name if user.role else "reader",
        },
    }


@router.put("/profile/preferences")
def update_preferences(
    payload: PreferencesRequest,
    db: Session = Depends(get_db),
    user: User = Depends(require_user),
) -> dict:
    """Persist reader location, language, and alert preferences."""
    pref = db.query(UserPreference).filter_by(user_id=user.id).first()
    if not pref:
        pref = UserPreference(user_id=user.id)
        db.add(pref)

    if payload.default_district_slug:
        dist = db.query(District).filter_by(slug=payload.default_district_slug).first()
        pref.default_district_id = dist.id if dist else None

    pref.preferred_language = payload.preferred_language
    pref.alert_frequency = payload.alert_frequency
    pref.quiet_hours_start = payload.quiet_hours_start
    pref.quiet_hours_end = payload.quiet_hours_end
    pref.browser_notifications_enabled = payload.browser_notifications_enabled
    pref.email_notifications_enabled = payload.email_notifications_enabled
    db.commit()
    return {"status": "ok"}


class LanguageToggleRequest(BaseModel):
    lang: str


@router.post("/language")
def set_ui_language(
    payload: LanguageToggleRequest,
    response: Response,
    db: Session = Depends(get_db),
    user: User | None = Depends(get_current_user),
) -> dict:
    """Persist selected UI language ('en' or 'ta') in a cookie and user preference."""
    code = payload.lang.strip().lower()
    if code not in ("en", "ta"):
        raise HTTPException(status_code=400, detail="Unsupported language code. Use 'en' or 'ta'.")
    response.set_cookie(key="civic_lang", value=code, httponly=False, samesite="lax", max_age=31536000)
    if user:
        pref = db.query(UserPreference).filter_by(user_id=user.id).first()
        if not pref:
            pref = UserPreference(user_id=user.id, preferred_language=code)
            db.add(pref)
        else:
            pref.preferred_language = code
        db.commit()
    return {"status": "ok", "lang": code}
