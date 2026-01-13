"""Configuration module for the Flask application.

This keeps environment-specific settings isolated from app wiring logic so
that scaling to multiple environments is straightforward.
"""

from dataclasses import dataclass
import os


@dataclass(frozen=True)
class BaseConfig:
    """Base configuration shared by all environments."""

    # NOTE: Adjust the cache lifetime for static files to match your release cadence.
    # A full day is a safe default for a SaaS app that deploys frequently.
    SEND_FILE_MAX_AGE_DEFAULT: int = 60 * 60 * 24

    # Flask will use this for session cookies and other internal crypto.
    # Always set this in production via environment variables and keep it
    # consistent across replicas so sessions/CSRF tokens remain valid.
    SECRET_KEY: str = os.getenv("SECRET_KEY", "change-me")

    # Optional flag to indicate if dotenv was loaded (set at runtime by the app).
    DOTENV_LOADED: bool = False


@dataclass(frozen=True)
class DevelopmentConfig(BaseConfig):
    """Local development configuration."""

    DEBUG: bool = True
    # Relaxed CSP for development (allows inline scripts for faster iteration).
    CSP_REPORT_ONLY: bool = True
    CSP_ALLOW_INLINE_SCRIPTS: bool = True


@dataclass(frozen=True)
class ProductionConfig(BaseConfig):
    """Production configuration with sane defaults."""

    DEBUG: bool = False
    # Production security defaults.
    SESSION_COOKIE_SECURE: bool = True
    SESSION_COOKIE_HTTPONLY: bool = True
    SESSION_COOKIE_SAMESITE: str = "Lax"
    PREFERRED_URL_SCHEME: str = "https"
    HSTS_MAX_AGE: int = 31536000
    HSTS_INCLUDE_SUBDOMAINS: bool = True
    HSTS_PRELOAD: bool = False
    # Strict CSP in production.
    CSP_REPORT_ONLY: bool = False
    CSP_ALLOW_INLINE_SCRIPTS: bool = False
