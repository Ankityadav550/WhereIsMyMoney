from __future__ import annotations

from datetime import datetime, timedelta, timezone
import hashlib
import re
import secrets
from typing import Any

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerifyMismatchError
import jwt

from backend import config

_ph = PasswordHasher()
_ALGORITHM = "HS256"

_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def validate_email_format(email: str) -> str:
    normalized = (email or "").strip().lower()
    if not _EMAIL_RE.match(normalized):
        raise ValueError("Enter a valid email address.")
    return normalized


def validate_password_strength(password: str) -> None:
    if not password or len(password) < 8:
        raise ValueError("Password must be at least 8 characters long.")
    if not re.search(r"[A-Z]", password):
        raise ValueError("Password must include at least one uppercase letter.")
    if not re.search(r"[a-z]", password):
        raise ValueError("Password must include at least one lowercase letter.")
    if not re.search(r"\d", password):
        raise ValueError("Password must include at least one number.")
    if not re.search(r"[^A-Za-z0-9]", password):
        raise ValueError("Password must include at least one special character.")


def hash_password(password: str) -> str:
    """Hash a plaintext password using Argon2id."""
    return _ph.hash(password)


def verify_password(plain_password: str, password_hash: str) -> bool:
    """Verify a plaintext password against an Argon2id hash."""
    if not plain_password or not password_hash:
        return False
    try:
        return bool(_ph.verify(password_hash, plain_password))
    except (VerifyMismatchError, InvalidHashError):
        return False


def generate_opaque_token() -> str:
    """Generate a cryptographically secure URL-safe opaque token."""
    return secrets.token_urlsafe(48)


def hash_token(raw_token: str) -> str:
    """Return SHA-256 hex digest of an opaque token for safe DB storage."""
    return hashlib.sha256((raw_token or "").encode("utf-8")).hexdigest()


def create_access_token(
    user_id: int,
    email: str,
    expires_delta: timedelta | None = None,
) -> str:
    """Create a short-lived signed JWT access token."""
    now = datetime.now(timezone.utc)
    delta = expires_delta or timedelta(minutes=config.get_access_token_minutes())
    payload: dict[str, Any] = {
        "sub": str(user_id),
        "email": email,
        "type": "access",
        "iat": int(now.timestamp()),
        "exp": int((now + delta).timestamp()),
        "jti": secrets.token_hex(8),
    }
    return jwt.encode(payload, config.get_jwt_secret(), algorithm=_ALGORITHM)


def decode_access_token(token: str) -> dict[str, Any]:
    """Decode and validate a JWT access token."""
    try:
        payload = jwt.decode(token, config.get_jwt_secret(), algorithms=[_ALGORITHM])
    except jwt.ExpiredSignatureError as exc:
        raise ValueError("Access token has expired.") from exc
    except jwt.PyJWTError as exc:
        raise ValueError("Invalid authentication token.") from exc

    if payload.get("type") != "access" or not payload.get("sub"):
        raise ValueError("Invalid token claims.")
    return payload
