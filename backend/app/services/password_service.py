"""Changing and resetting passwords. Every change ends the user's other sessions."""
from __future__ import annotations

import hashlib
import logging
import secrets
from datetime import timedelta

from sqlalchemy import update
from sqlalchemy.orm import Session

from app.core.clock import utcnow
from app.core.config import get_settings
from app.core.security import hash_password
from app.models.account_security import PasswordReset
from app.models.user import User
from app.services import email_service, login_guard
from app.services.audit_service import log_event

logger = logging.getLogger("civicai")
settings = get_settings()


def _hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def create_link(db: Session, user: User, minutes: int, created_by: int | None = None) -> str:
    """A new one-time link. Earlier unused links for this user stop working."""
    now = utcnow()
    db.execute(update(PasswordReset).where(PasswordReset.user_id == user.id, PasswordReset.used_at.is_(None)).values(used_at=now))
    token = secrets.token_urlsafe(32)
    db.add(PasswordReset(user_id=user.id, token_hash=_hash(token), created_by=created_by, created_at=now, expires_at=now + timedelta(minutes=minutes)))
    db.commit()
    # After '#', so browsers do not send the secret to servers or in Referer headers.
    return f"{settings.APP_URL.rstrip('/')}/reset-password#{token}"


def set_password(db: Session, user: User, password: str) -> None:
    user.password_hash = hash_password(password)
    user.token_version += 1
    db.execute(update(PasswordReset).where(PasswordReset.user_id == user.id, PasswordReset.used_at.is_(None)).values(used_at=utcnow()))
    db.commit()


def use_link(db: Session, token: str, password: str, address: str) -> bool:
    """Set the password if the link is valid. Marking it used first means it can only work once."""
    now = utcnow()
    link = db.query(PasswordReset).filter(PasswordReset.token_hash == _hash(token)).first()
    if link is None:
        return False
    user = db.get(User, link.user_id)
    if user is None or not user.is_active:
        return False
    claimed = db.execute(update(PasswordReset).where(PasswordReset.id == link.id, PasswordReset.used_at.is_(None), PasswordReset.expires_at > now).values(used_at=now))
    if claimed.rowcount != 1:
        db.rollback()
        return False
    if link.created_by is None:  # it came by email, so the address is theirs
        user.email_confirmed_at = user.email_confirmed_at or now
    set_password(db, user, password)
    login_guard.clear_email(db, user.email, address)
    log_event(db, None, "PASSWORD_RESET", "Password changed with a reset link", user_id=user.id)
    return True


def email_link(email: str) -> None:
    """Background job, so the reply takes the same time whether or not the account exists."""
    from app.core.database import SessionLocal
    db = SessionLocal()
    try:
        user = db.query(User).filter(User.email == email).first()
        if user is None or not user.is_active or not login_guard.email_allowed(db, "reset", email):
            return
        link = create_link(db, user, settings.RESET_LINK_MINUTES)
        email_service.send(user.email, "Reset your CivicAI password", f"""Hello,

Use this link to choose a new password. It works once, for {settings.RESET_LINK_MINUTES} minutes:

{link}

If you did not ask for this, ignore this email. Your password has not changed.
""")
    except Exception as exc:  # no address or link in the log
        logger.error("A password reset email could not be sent: %s", type(exc).__name__)
    finally:
        db.close()
