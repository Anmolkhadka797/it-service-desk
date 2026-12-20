"""Password hashing and short-lived, revocable opaque session tokens."""
import hashlib
import hmac
import secrets

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from .models import SessionToken, User, now

ITERATIONS = 600_000
SESSION_SECONDS = 8 * 60 * 60


def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    value = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, ITERATIONS)
    return f"{ITERATIONS}${salt.hex()}${value.hex()}"


def verify_password(password: str, stored: str) -> bool:
    try:
        rounds, salt, digest = stored.split("$")
        value = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), bytes.fromhex(salt), int(rounds))
        return hmac.compare_digest(value.hex(), digest)
    except (TypeError, ValueError):
        return False


def token_digest(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def issue_session(db: Session, user: User) -> str:
    db.execute(delete(SessionToken).where(SessionToken.expires_at <= now()))
    raw = secrets.token_urlsafe(32)
    db.add(SessionToken(digest=token_digest(raw), user_id=user.id, expires_at=now() + SESSION_SECONDS))
    return raw


def get_session_user(db: Session, token: str) -> User | None:
    if len(token) > 128:
        return None
    return db.scalar(select(User).join(SessionToken, SessionToken.user_id == User.id)
                     .where(SessionToken.digest == token_digest(token), SessionToken.expires_at > now()))
