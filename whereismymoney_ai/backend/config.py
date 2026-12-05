from __future__ import annotations

import logging
import os
import secrets
from urllib.parse import urlparse
from dotenv import load_dotenv

load_dotenv()

_FALLBACK_DEV_SECRET = secrets.token_hex(32)


def get_logger(name: str = "whereismymoney") -> logging.Logger:
    """Return a configured application logger."""
    logger = logging.getLogger(name)
    if not logger.handlers:
        handler = logging.StreamHandler()
        handler.setFormatter(
            logging.Formatter("%(asctime)s | %(levelname)s | %(name)s | %(message)s")
        )
        logger.addHandler(handler)
    logger.setLevel(os.getenv("LOG_LEVEL", "INFO").upper())
    return logger


def get_environment() -> str:
    """Return current deployment environment ('development' or 'production')."""
    load_dotenv(override=False)
    return (os.getenv("ENVIRONMENT") or "development").strip().lower()


def is_development() -> bool:
    return get_environment() != "production"


def get_jwt_secret() -> str:
    """Return JWT signing key from environment, enforcing strong secrets in production."""
    load_dotenv(override=False)
    secret = (os.getenv("JWT_SECRET_KEY") or "").strip()
    if secret and secret != "change-me-to-a-long-random-secret":
        return secret
    if not is_development():
        raise RuntimeError("JWT_SECRET_KEY must be configured with a strong secret in production.")
    return _FALLBACK_DEV_SECRET


def get_access_token_minutes() -> int:
    load_dotenv(override=False)
    try:
        return max(1, int(os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", "15")))
    except ValueError:
        return 15


def get_refresh_token_days() -> int:
    load_dotenv(override=False)
    try:
        return max(1, int(os.getenv("REFRESH_TOKEN_EXPIRE_DAYS", "7")))
    except ValueError:
        return 7


def is_cookie_secure() -> bool:
    load_dotenv(override=False)
    val = (os.getenv("COOKIE_SECURE") or "").strip().lower()
    if val in {"true", "false"}:
        return val == "true"
    return not is_development()


def get_cookie_samesite() -> str:
    load_dotenv(override=False)
    val = (os.getenv("COOKIE_SAMESITE") or "").strip().lower()
    if val in {"lax", "strict", "none"}:
        return val
    if is_cookie_secure() and not is_development():
        return "none"
    return "lax"


def get_demo_account_email() -> str:
    return (os.getenv("DEMO_ACCOUNT_EMAIL") or "demo@whereismymoney.local").strip().lower()


def get_demo_account_password() -> str:
    env_pw = (os.getenv("DEMO_ACCOUNT_PASSWORD") or "").strip()
    if env_pw:
        return env_pw
    if not is_development():
        raise RuntimeError(
            "DEMO_ACCOUNT_PASSWORD must be explicitly configured when migrating or seeding in production."
        )
    return "DemoPass@123"


def get_max_upload_bytes() -> int:
    load_dotenv(override=False)
    try:
        mb = max(1, int(os.getenv("MAX_UPLOAD_SIZE_MB", "10")))
    except ValueError:
        mb = 10
    return mb * 1024 * 1024


def _normalize_origin(raw_origin: str) -> str:
    cleaned = (raw_origin or "").strip().strip('"').strip("'").rstrip("/")
    if not cleaned:
        return ""
    parsed = urlparse(cleaned)
    if parsed.scheme and parsed.netloc:
        return f"{parsed.scheme.lower()}://{parsed.netloc.lower()}"
    return cleaned


def get_cors_origins() -> list[str]:
    load_dotenv(override=False)
    raw = (os.getenv("CORS_ALLOWED_ORIGINS") or os.getenv("FRONTEND_URL") or "").strip()
    if raw:
        origins: list[str] = []
        for item in raw.split(","):
            norm = _normalize_origin(item)
            if norm and norm not in origins:
                origins.append(norm)
        return origins
    if is_development():
        return [
            "http://localhost:5173",
            "http://127.0.0.1:5173",
            "http://localhost:3000",
            "http://127.0.0.1:3000",
        ]
    return []


def get_cors_origin_regex() -> str | None:
    load_dotenv(override=False)
    explicit = (os.getenv("CORS_ORIGIN_REGEX") or "").strip()
    if explicit:
        return explicit
    return r"https?://(localhost|127\.0\.0\.1)(:\d+)?" if is_development() else None


def get_groq_api_key() -> str:
    """Return the configured Groq API key (server-side only)."""
    load_dotenv(override=False)
    return (os.getenv("GROQ_API_KEY") or "").strip()


def has_groq_api_key() -> bool:
    """Return True if a non-empty Groq API key is configured."""
    return bool(get_groq_api_key())


def get_groq_model() -> str:
    """Return the configured Groq model name."""
    load_dotenv(override=False)
    return (os.getenv("GROQ_MODEL") or "openai/gpt-oss-120b").strip()
