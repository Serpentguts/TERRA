"""Explicit PostgreSQL connection configuration; importing never connects."""
import os
from sqlalchemy import create_engine
from sqlalchemy.engine import make_url


def database_url():
    raw = os.environ.get("TERRA_DATABASE_URL", "").strip()
    if not raw:
        raise ValueError("TERRA_DATABASE_URL must be set for database operations")
    url = make_url(raw)
    if url.drivername != "postgresql+psycopg":
        raise ValueError("Use a postgresql+psycopg database URL")
    return url


def build_engine():
    # Keep bound values out of statement diagnostics, including observation writes.
    return create_engine(database_url(), pool_pre_ping=True, hide_parameters=True,
                         connect_args={"connect_timeout": 5})
