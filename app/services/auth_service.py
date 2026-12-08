"""Authentication, JWT cookie session management, and RBAC dependencies."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

import bcrypt
import jwt
from fastapi import Cookie, Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

from app.config import get_settings
from app.database.models import Role, User, UserPreference
from app.database.session import get_db

SESSION_COOKIE_NAME = "civic_session"


def hash_password(plain_password: str) -> str:
    """Hash a plaintext password using bcrypt."""
    return bcrypt.hashpw(plain_password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Verify a plaintext password against its bcrypt hash."""
    try:
        return bcrypt.checkpw(plain_password.encode("utf-8"), hashed_password.encode("utf-8"))
    except Exception:
        return False


def create_session_token(user: User) -> str:
    """Create a signed JWT token for browser cookie or API Bearer auth."""
    settings = get_settings()
    now = datetime.now(timezone.utc)
    payload = {
        "sub": str(user.id),
        "email": user.email,
        "role": user.role.name if user.role else "reader",
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(hours=settings.session_expire_hours)).timestamp()),
    }
    return jwt.encode(payload, settings.secret_key, algorithm="HS256")


def decode_session_token(token: str) -> dict | None:
    """Decode and validate a signed session token."""
    settings = get_settings()
    try:
        return jwt.decode(token, settings.secret_key, algorithms=["HS256"])
    except jwt.PyJWTError:
        return None


def get_current_user(
    request: Request,
    db: Session = Depends(get_db),
    civic_session: str | None = Cookie(default=None),
) -> User | None:
    """Resolve authenticated user from cookie or Authorization Bearer header."""
    token = civic_session
    auth_header = request.headers.get("Authorization", "")
    if not token and auth_header.lower().startswith("bearer "):
        token = auth_header.split(" ", 1)[1].strip()
    if not token:
        return None
    payload = decode_session_token(token)
    if not payload or "sub" not in payload:
        return None
    try:
        user_id = int(payload["sub"])
    except ValueError:
        return None
    user = db.query(User).filter(User.id == user_id, User.is_active.is_(True)).first()
    return user


def require_user(user: User | None = Depends(get_current_user)) -> User:
    """Require an authenticated active user."""
    if not user:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Authentication required.")
    return user


def require_admin(user: User = Depends(require_user)) -> User:
    """Require admin or editor role for administrative actions."""
    role_name = user.role.name if user.role else "reader"
    if role_name not in ("admin", "editor"):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Administrator privileges required.")
    return user


def register_user(db: Session, email: str, full_name: str, password: str) -> User:
    """Create a new reader user with default preferences."""
    norm_email = email.strip().lower()
    if db.query(User).filter_by(email=norm_email).first():
        raise ValueError("An account with this email already exists.")
    reader_role = db.query(Role).filter_by(name="reader").one()
    user = User(
        email=norm_email,
        full_name=full_name.strip() or "Reader",
        password_hash=hash_password(password),
        role_id=reader_role.id,
    )
    db.add(user)
    db.flush()
    db.add(UserPreference(user_id=user.id))
    db.commit()
    db.refresh(user)
    return user
