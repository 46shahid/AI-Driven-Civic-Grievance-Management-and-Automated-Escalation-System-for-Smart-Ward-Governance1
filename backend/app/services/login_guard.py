"""Limits on repeated sign-in, registration and reset requests.

Attempts are kept in the database, so the limits hold across restarts and workers. Each attempt is written before it
is counted, so sending many at once does not get around a limit.
"""
from __future__ import annotations

import hashlib
import hmac
import math
from datetime import timedelta

from fastapi import HTTPException, Request
from sqlalchemy import delete
from sqlalchemy.orm import Session

from app.core.clock import utcnow
from app.core.config import get_settings
from app.models.account_security import AuthAttempt

settings = get_settings()
KEEP = timedelta(days=1)


def client_address(request: Request) -> str:
    """The connecting address. Behind a proxy, start uvicorn with --proxy-headers and --forwarded-allow-ips."""
    return request.client.host if request.client else "unknown"


def _key(kind: str, *values: str) -> str:
    message = "\0".join([kind, *(v.strip().lower() for v in values)])
    return hmac.new(settings.JWT_SECRET.encode(), message.encode(), hashlib.sha256).hexdigest()


def _rules(email: str, address: str) -> list[tuple[str, int]]:
    n = settings.LOGIN_MAX_FAILURES
    rules = [(_key("email+address", email, address), n), (_key("email", email), n * 5)]
    if settings.LOGIN_MAX_FAILURES_PER_ADDRESS:
        rules.append((_key("address", address), settings.LOGIN_MAX_FAILURES_PER_ADDRESS))
    return rules


def _take(db: Session, rules: list[tuple[str, int]], window: timedelta) -> tuple[list[int], int]:
    """Record one attempt per rule. Returns the new row ids and how many seconds to wait (0 = allowed)."""
    now = utcnow()
    db.execute(delete(AuthAttempt).where(AuthAttempt.created_at < now - KEEP))
    rows = [AuthAttempt(key=key, created_at=now) for key, _ in rules]
    db.add_all(rows)
    db.commit()
    ids, wait = [r.id for r in rows], 0
    for key, limit in rules:
        times = [t for (t,) in db.query(AuthAttempt.created_at).filter(AuthAttempt.key == key, AuthAttempt.created_at > now - window)
                 .order_by(AuthAttempt.created_at.desc()).limit(limit + 1)]
        if len(times) > limit:
            wait = max(wait, math.ceil((times[limit] + window - now).total_seconds()), 1)
    if wait:
        _forget(db, ids)  # a refused attempt does not make the wait longer
    return ids, wait


def _forget(db: Session, ids: list[int]) -> None:
    db.execute(delete(AuthAttempt).where(AuthAttempt.id.in_(ids)))
    db.commit()


def _refuse(wait: int) -> None:
    minutes = math.ceil(wait / 60)
    raise HTTPException(429, f"Too many attempts. Try again in {minutes} minute{'' if minutes == 1 else 's'}.", headers={"Retry-After": str(wait)})


def begin_login(db: Session, email: str, address: str) -> list[int]:
    """Call before checking a password. Call `login_succeeded` if it was right; otherwise the attempt counts as a failure."""
    ids, wait = _take(db, _rules(email, address), timedelta(minutes=settings.LOGIN_WINDOW_MINUTES))
    if wait:
        _refuse(wait)
    return ids


def login_succeeded(db: Session, email: str, address: str, ids: list[int]) -> None:
    """Forget this attempt and this person's earlier typing mistakes from the same address."""
    db.execute(delete(AuthAttempt).where(AuthAttempt.key == _key("email+address", email, address)))
    _forget(db, ids)


def clear_email(db: Session, email: str, address: str) -> None:
    """After a completed password reset."""
    db.execute(delete(AuthAttempt).where(AuthAttempt.key.in_([_key("email", email), _key("email+address", email, address)])))
    db.commit()


def limit_by_address(db: Session, kind: str, address: str) -> None:
    """At most REQUESTS_PER_HOUR_PER_ADDRESS of one kind (0 turns this off)."""
    if settings.REQUESTS_PER_HOUR_PER_ADDRESS:
        _, wait = _take(db, [(_key(kind, address), settings.REQUESTS_PER_HOUR_PER_ADDRESS)], timedelta(hours=1))
        if wait:
            _refuse(wait)


def reset_email_allowed(db: Session, email: str) -> bool:
    """At most 3 reset emails an hour to one person. Never reported to the caller, who may not be that person."""
    return not _take(db, [(_key("reset", email), 3)], timedelta(hours=1))[1]
