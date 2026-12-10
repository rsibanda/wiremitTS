"""Database connection settings and helper.

All settings come from environment variables so nothing secret is in the code.
"""

import os
from collections.abc import Iterator

import psycopg
from psycopg.rows import dict_row


def connection_info() -> str:
    """Build a libpq connection string from environment variables.

    DATABASE_URL (one connection string, as hosted databases like Neon give
    you) wins if it is set; otherwise the separate DB_* variables are used.
    """
    database_url = os.getenv("DATABASE_URL")
    if database_url:
        return psycopg.conninfo.make_conninfo(
            database_url, connect_timeout=os.getenv("DB_CONNECT_TIMEOUT", "5")
        )
    return psycopg.conninfo.make_conninfo(
        host=os.getenv("DB_HOST", "localhost"),
        port=os.getenv("DB_PORT", "5432"),
        dbname=os.getenv("DB_NAME", "wiremit"),
        user=os.getenv("DB_USER", "postgres"),
        password=os.getenv("DB_PASSWORD", ""),
        connect_timeout=os.getenv("DB_CONNECT_TIMEOUT", "3"),
        # "prefer" works locally; hosted databases (e.g. Neon) need "require".
        sslmode=os.getenv("DB_SSLMODE", "prefer"),
    )


def get_connection() -> Iterator[psycopg.Connection]:
    """FastAPI dependency: one connection per request, rows returned as dicts.

    Used as a context manager, psycopg commits when the request succeeds and
    rolls back if an exception is raised.
    """
    with psycopg.connect(connection_info(), row_factory=dict_row) as conn:
        yield conn
