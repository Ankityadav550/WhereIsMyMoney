from __future__ import annotations

import logging
import os
from dotenv import load_dotenv

load_dotenv()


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
