import importlib.util
from collections.abc import Iterator
from datetime import date, timedelta
from pathlib import Path
from types import ModuleType

import pytest
from alembic.operations import Operations
from alembic.runtime.migration import MigrationContext
from sqlalchemy import create_engine, text
from sqlalchemy.engine import Connection

MIGRATION_PATH = (
    Path(__file__).resolve().parents[2]
    / "migrations"
    / "versions"
    / "0003_seed_customers_sites_jobs.py"
)


def _load_migration() -> ModuleType:
    spec = importlib.util.spec_from_file_location("seed_data_migration", MIGRATION_PATH)
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


MIGRATION = _load_migration()


@pytest.fixture
def migration_connection() -> Iterator[Connection]:
    engine = create_engine("sqlite://")
    try:
        with engine.connect() as connection:
            connection.execute(text("PRAGMA foreign_keys = ON"))
            _create_schema(connection)
            connection.execute(
                text("INSERT INTO users (id, email) VALUES (:id, :email)"),
                [
                    {"id": 1, "email": "usman@fieldforce.test"},
                    {"id": 2, "email": "hira@fieldforce.test"},
                    {"id": 3, "email": "ali@fieldforce.test"},
                ],
            )
            yield connection
    finally:
        engine.dispose()


def _create_schema(connection: Connection) -> None:
    statements = (
        """
        CREATE TABLE users (
            id INTEGER PRIMARY KEY,
            email TEXT NOT NULL UNIQUE
        )
        """,
        """
        CREATE TABLE customers (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            contact_name TEXT NOT NULL,
            phone TEXT NOT NULL,
            email TEXT NOT NULL
        )
        """,
        """
        CREATE TABLE sites (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            customer_id INTEGER NOT NULL REFERENCES customers(id),
            name TEXT NOT NULL,
            address TEXT NOT NULL,
            latitude REAL NOT NULL,
            longitude REAL NOT NULL
        )
        """,
        """
        CREATE TABLE jobs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL,
            description TEXT NOT NULL,
            site_id INTEGER NOT NULL REFERENCES sites(id),
            job_date DATE NOT NULL,
            window_start TIME NOT NULL,
            window_end TIME NOT NULL,
            priority TEXT NOT NULL,
            assigned_to INTEGER REFERENCES users(id),
            status TEXT NOT NULL,
            failure_reason TEXT
        )
        """,
    )
    for statement in statements:
        connection.execute(text(statement))


def _run_migration(operation: str, connection: Connection) -> None:
    with Operations.context(MigrationContext.configure(connection)):
        getattr(MIGRATION, operation)()


def test_upgrade_seeds_every_job_status_for_today(migration_connection: Connection) -> None:
    _run_migration("upgrade", migration_connection)

    today_value = migration_connection.execute(text("SELECT CURRENT_DATE")).scalar_one()
    today = date.fromisoformat(str(today_value))
    today_jobs = migration_connection.execute(
        text("SELECT status FROM jobs WHERE job_date = :today"),
        {"today": today.isoformat()},
    ).scalars()
    job_dates = migration_connection.execute(text("SELECT job_date FROM jobs")).scalars()

    assert set(today_jobs) == {"Created", "Assigned", "Started", "Completed", "Failed"}
    assert migration_connection.execute(text("SELECT COUNT(*) FROM customers")).scalar_one() == 5
    assert migration_connection.execute(text("SELECT COUNT(*) FROM sites")).scalar_one() == 10
    assert migration_connection.execute(text("SELECT COUNT(*) FROM jobs")).scalar_one() == 30
    week_start = today - timedelta(days=today.weekday())
    assert all(
        week_start <= date.fromisoformat(str(job_date)) <= week_start + timedelta(days=6)
        for job_date in job_dates
    )


def test_upgrade_fails_when_seeded_field_staff_are_missing(
    migration_connection: Connection,
) -> None:
    migration_connection.execute(
        text("DELETE FROM users WHERE email = :email"),
        {"email": "hira@fieldforce.test"},
    )

    with pytest.raises(RuntimeError, match="Seed migration requires users from 0002"):
        _run_migration("upgrade", migration_connection)


def test_downgrade_preserves_unrelated_rows(migration_connection: Connection) -> None:
    migration_connection.execute(
        text(
            """
            INSERT INTO customers (id, name, contact_name, phone, email)
            VALUES (100, 'Existing customer', 'Existing contact', '555-0100', 'existing@test')
            """
        )
    )
    migration_connection.execute(
        text(
            """
            INSERT INTO sites (id, customer_id, name, address, latitude, longitude)
            VALUES (100, 100, 'Existing site', 'Existing address', 31.5, 74.3)
            """
        )
    )
    migration_connection.execute(
        text(
            """
            INSERT INTO jobs (
                id, title, description, site_id, job_date, window_start, window_end,
                priority, status
            )
            VALUES (100, 'Existing job', 'Keep this row', 100, CURRENT_DATE,
                    '09:00', '10:00', 'Normal', 'Created')
            """
        )
    )

    _run_migration("upgrade", migration_connection)
    _run_migration("downgrade", migration_connection)

    assert migration_connection.execute(text("SELECT COUNT(*) FROM customers")).scalar_one() == 1
    assert migration_connection.execute(text("SELECT COUNT(*) FROM sites")).scalar_one() == 1
    assert migration_connection.execute(text("SELECT COUNT(*) FROM jobs")).scalar_one() == 1
    assert (
        migration_connection.execute(text("SELECT title FROM jobs")).scalar_one() == "Existing job"
    )
