"""Shared database helper utilities for the Flask SaaS template.

This module centralizes database connection configuration so every part of the
app uses the same settings (pool sizes, timeouts, etc.). It does not execute any
queries itself; instead, it provides a consistent entry point for code that
needs a database connection.

When the data layer is introduced, import `get_engine()` or `get_connection()`
from this module rather than creating new connections ad-hoc.
"""

from __future__ import annotations

from contextlib import contextmanager
from functools import lru_cache
import os
from typing import Generator

from sqlalchemy import create_engine
from sqlalchemy.engine import Connection, Engine


def _build_database_url() -> str:
    """Build a SQLAlchemy database URL from environment variables.

    We support two configuration styles:
    1. DATABASE_URL: full SQLAlchemy URL, e.g. postgresql+psycopg2://user:pass@host/db
    2. DB_HOST/DB_PORT/DB_USER/DB_PASSWORD/DB_NAME: legacy individual fields.
    """

    database_url = os.getenv("DATABASE_URL")
    if database_url:
        return database_url

    host = os.getenv("DB_HOST", "127.0.0.1")
    port = os.getenv("DB_PORT", "5432")
    user = os.getenv("DB_USER", "wts_user")
    password = os.getenv("DB_PASSWORD", "changeme")
    name = os.getenv("DB_NAME", "wts_platform")

    # NOTE: psycopg2 is the default Postgres driver used by SQLAlchemy.
    return f"postgresql+psycopg2://{user}:{password}@{host}:{port}/{name}"


@lru_cache(maxsize=1)
def get_engine() -> Engine:
    """Return a shared SQLAlchemy engine.

    The engine manages a connection pool internally. Reusing a single engine
    helps avoid extra pool creation and ensures consistent settings everywhere.
    """

    return create_engine(
        _build_database_url(),
        pool_pre_ping=True,
        pool_size=int(os.getenv("DB_POOL_SIZE", "5")),
        max_overflow=int(os.getenv("DB_MAX_OVERFLOW", "10")),
        pool_timeout=int(os.getenv("DB_POOL_TIMEOUT", "30")),
    )


@contextmanager
def get_connection() -> Generator[Connection, None, None]:
    """Yield a database connection wrapped in a transaction.

    SQLAlchemy 2.x requires an explicit transaction for writes to persist.
    Using `engine.begin()` ensures that any INSERT/UPDATE/DELETE inside this
    context is committed on success and rolled back on error.
    """

    with get_engine().begin() as connection:
        yield connection


def dispose_engine() -> None:
    """Dispose of the shared engine and its connection pool.

    This is useful in tests or when hot-reloading where you want to reset
    pooled connections and ensure a fresh connection set is created.
    """

    get_engine().dispose()
    get_engine.cache_clear()
