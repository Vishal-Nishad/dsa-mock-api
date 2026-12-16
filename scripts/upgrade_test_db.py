"""Safely apply Alembic migrations to the dedicated PostgreSQL test database.

Required environment variable:
    TEST_DATABASE_URL=postgresql+psycopg://...@localhost:5433/tech_arena_test
    $env:TEST_DATABASE_URL = "postgresql+psycopg://tech_arena_app:YOUR_PASSWORD@localhost:5433/tech_arena_test"

This script refuses to run unless the URL and server both identify tech_arena_test.
It does not change .env or the SQLite test configuration.
"""
from __future__ import annotations

import os
from pathlib import Path

from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url


PROJECT_ROOT = Path(__file__).resolve().parents[1]
EXPECTED_DATABASE = "tech_arena_test"


def main() -> None:
    raw_url = os.environ.get("TEST_DATABASE_URL")
    if not raw_url:
        raise SystemExit(
            "TEST_DATABASE_URL is missing. Set it in PowerShell and retry."
        )

    url = make_url(raw_url)
    if url.get_backend_name() != "postgresql":
        raise SystemExit("Refusing to migrate: TEST_DATABASE_URL must be PostgreSQL.")
    if url.database != EXPECTED_DATABASE:
        raise SystemExit(
            f"Refusing to migrate database {url.database!r}; "
            f"expected {EXPECTED_DATABASE!r}."
        )

    # Verify the server-side database name before Alembic can execute DDL.
    engine = create_engine(url, pool_pre_ping=True)
    try:
        with engine.connect() as connection:
            actual_database = connection.scalar(text("SELECT current_database()"))
            if actual_database != EXPECTED_DATABASE:
                raise SystemExit(
                    f"Refusing to migrate: server reports {actual_database!r}, "
                    f"not {EXPECTED_DATABASE!r}."
                )
    finally:
        engine.dispose()

    # migrations/env.py reads Settings.DATABASE_URL. Environment variables take
    # precedence over the local .env file, so this process is pinned to test DB.
    os.environ["DATABASE_URL"] = url.render_as_string(hide_password=False)
    os.chdir(PROJECT_ROOT)

    config = Config(str(PROJECT_ROOT / "alembic.ini"))
    print(f"Verified target database: {EXPECTED_DATABASE}")
    command.upgrade(config, "head")
    print("PostgreSQL test database migrations are at Alembic head.")


if __name__ == "__main__":
    main()
