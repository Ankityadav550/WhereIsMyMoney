from __future__ import annotations

import logging
import os
import secrets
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
    return (os.getenv("COOKIE_SECURE") or "false").strip().lower() == "true"


def get_demo_account_email() -> str:
    return (os.getenv("DEMO_ACCOUNT_EMAIL") or "demo@whereismymoney.local").strip().lower()


def get_demo_account_password() -> str:
    return (os.getenv("DEMO_ACCOUNT_PASSWORD") or "DemoPass@123").strip()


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
    return (os.getenv("GROQ_MODEL") or "llama-3.3-70b-versatile").strip()
