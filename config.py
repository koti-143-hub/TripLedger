"""Application configuration loaded from environment variables."""

import os
from dotenv import load_dotenv

load_dotenv()


def _as_bool(value: str | None, default: bool = False) -> bool:
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


_IS_VERCEL = bool(os.environ.get("VERCEL"))


class Config:
    """Base configuration for BudgetTrip."""

    SECRET_KEY = os.environ.get("SECRET_KEY") or os.urandom(32).hex()
    DEBUG = _as_bool(os.environ.get("FLASK_DEBUG"), default=False)
    TESTING = False
    CSRF_ENABLED = True

    # Secure session & static asset caching defaults
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    SESSION_COOKIE_SECURE = _as_bool(os.environ.get("SESSION_COOKIE_SECURE"), default=_IS_VERCEL)
    SEND_FILE_MAX_AGE_DEFAULT = 86400

    # MySQL connection settings
    MYSQL_HOST = os.environ.get("MYSQL_HOST", "localhost")
    MYSQL_PORT = int(os.environ.get("MYSQL_PORT", "3306"))
    MYSQL_USER = os.environ.get("MYSQL_USER", "root")
    MYSQL_PASSWORD = os.environ.get("MYSQL_PASSWORD", "")
    MYSQL_DATABASE = os.environ.get("MYSQL_DATABASE", "budgettrip")
    MYSQL_SSL_CA = os.environ.get("MYSQL_SSL_CA", "").strip()
    GOOGLE_MAPS_API_KEY = os.environ.get("GOOGLE_MAPS_API_KEY", "").strip()

    # Deterministic calculation constants (clearly disclosed in UI)
    MISC_PER_PERSON_PER_DAY = 150.0
    ESTIMATED_LOCAL_KM_PER_DAY = 15.0
    MAX_TRAVELLERS = 30
    MAX_DAYS = 30
    MAX_BUDGET = 10_000_000.0
