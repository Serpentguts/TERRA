"""Explicit PostgreSQL connection configuration; importing never connects."""
import logging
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


def _statement_level(record):
    # DEBUG carries result rows independently of SQL parameter hiding.
    return record.levelno >= logging.INFO


def build_engine():
    # A dedicated logger keeps this filter local to TERRA, including option
    # engines and connections already open when an ancestor enables DEBUG.
    engine = create_engine(database_url(), pool_pre_ping=True, hide_parameters=True,
                           logging_name="terra_private", connect_args={"connect_timeout": 5})
    engine.logger.addFilter(_statement_level)
    return engine


def require_private_logging(engine):
    if (not engine.hide_parameters or engine.logging_name != "terra_private"
            or _statement_level not in engine.logger.filters):
        raise ValueError("Use the private database engine for observation storage")
