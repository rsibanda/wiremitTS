"""Test setup for the API tests.

The API tests run against a real PostgreSQL database, using the same DB_*
environment variables as the app. To avoid touching your demo data they use a
separate database (DB_TEST_NAME, default "wiremit_test"), which is created if
missing and reloaded from db/schema.sql and db/seed.sql before every test.
"""

import os
from pathlib import Path

import psycopg
import pytest

DB_DIR = Path(__file__).resolve().parent.parent / "db"
TEST_DB_NAME = os.getenv("DB_TEST_NAME", "wiremit_test")


def _ensure_test_database_exists() -> None:
    os.environ["DB_NAME"] = "postgres"  # connect to the default DB first
    from app.db import connection_info

    with psycopg.connect(connection_info(), autocommit=True) as conn:
        exists = conn.execute(
            "SELECT 1 FROM pg_database WHERE datname = %s", (TEST_DB_NAME,)
        ).fetchone()
        if not exists:
            conn.execute(f'CREATE DATABASE "{TEST_DB_NAME}"')
    os.environ["DB_NAME"] = TEST_DB_NAME  # from now on, the app uses the test DB


@pytest.fixture(scope="session")
def test_database():
    _ensure_test_database_exists()


@pytest.fixture
def client(test_database):
    """A test client backed by a freshly loaded database."""
    from fastapi.testclient import TestClient

    from app.db import connection_info
    from app.main import app

    schema = (DB_DIR / "schema.sql").read_text()
    seed = (DB_DIR / "seed.sql").read_text()
    with psycopg.connect(connection_info(), autocommit=True) as conn:
        conn.execute("DROP SCHEMA public CASCADE; CREATE SCHEMA public;")
        conn.execute(schema)
        conn.execute(seed)

    with TestClient(app) as test_client:
        yield test_client
