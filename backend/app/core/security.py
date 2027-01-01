"""Password hashing and JWT helpers."""
import hashlib
import hmac
from datetime import datetime, timedelta, timezone
from typing import Optional

import jwt
from passlib.context import CryptContext

from app.core.config import get_settings

settings = get_settings()
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")


def hash_password(password: str) -> str:
    return pwd_context.hash(password)


def verify_password(plain: str, hashed: str) -> bool:
    return pwd_context.verify(plain, hashed)


_NO_USER = hash_password("no such user")


def check_password(plain: str, hashed: Optional[str]) -> bool:
    """Takes as long for an unknown user as for a known one, so timing does not reveal who has an account."""
    return verify_password(plain, hashed or _NO_USER) and hashed is not None


def create_access_token(subject: str, role: str, version: int = 0, signed_in_at: Optional[int] = None) -> str:
    """`version` must match the user's token_version. `signed_in_at` is kept on renewal and caps the session."""
    now = datetime.now(timezone.utc)
    started = signed_in_at or int(now.timestamp())
    expire = min(now + timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES),
                 datetime.fromtimestamp(started, timezone.utc) + timedelta(hours=settings.SESSION_MAX_HOURS))
    to_encode = {"sub": subject, "role": role, "ver": version, "auth": started, "exp": expire}
    return jwt.encode(to_encode, settings.JWT_SECRET, algorithm=settings.JWT_ALGORITHM)


def decode_access_token(token: str) -> Optional[dict]:
    try:
        return jwt.decode(token, settings.JWT_SECRET, algorithms=[settings.JWT_ALGORITHM], options={"require": ["exp", "sub", "ver", "auth"]})
    except jwt.PyJWTError:
        return None


# ---- Links in emails. They have their own key, so a link can never be used to sign in.
def _link_key() -> bytes:
    return hmac.new(settings.JWT_SECRET.encode(), b"links in emails", hashlib.sha256).digest()


def _address_mark(email: str) -> str:
    return hashlib.sha256(email.lower().encode()).hexdigest()[:16]


def create_link_token(purpose: str, user_id: int, email: str, hours: Optional[int] = None) -> str:
    """Proves that the holder received an email at this address. Without `hours` it does not expire."""
    claims = {"aud": purpose, "sub": str(user_id), "to": _address_mark(email)}
    if hours:
        claims["exp"] = datetime.now(timezone.utc) + timedelta(hours=hours)
    return jwt.encode(claims, _link_key(), algorithm="HS256")


def link_token_user(purpose: str, token: str) -> Optional[tuple[int, str]]:
    """(user id, address mark) from a valid token. The caller compares the mark with `link_is_for`."""
    try:
        claims = jwt.decode(token, _link_key(), algorithms=["HS256"], audience=purpose, options={"require": ["sub", "to"]})
        return int(claims["sub"]), claims["to"]
    except jwt.PyJWTError:
        return None


def link_is_for(email: str, mark: str) -> bool:
    return hmac.compare_digest(_address_mark(email), mark)
