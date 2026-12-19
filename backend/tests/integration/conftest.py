import os
import subprocess
import sys
from collections.abc import AsyncIterator, Iterator
from pathlib import Path

import docker
import pytest
import pytest_asyncio
from docker.errors import DockerException
from sqlalchemy.engine import URL
from testcontainers.community.mysql import MySqlContainer

from app.core.config import get_settings
from app.db.engine import get_engine


@pytest.fixture(scope="session")
def mysql_database() -> Iterator[str]:
    """Start a migrated MySQL database shared by the integration tests."""
    client = None
    try:
        client = docker.from_env()
        client.ping()
    except DockerException:
        if os.environ.get("FIELDFORCE_REQUIRE_DOCKER") == "1":
            raise
        pytest.skip("Docker is required for MySQL integration tests.")
    finally:
        if client is not None:
            client.close()

    container = MySqlContainer(
        "mysql:8.4",
        username="fieldforce_test",
        password="fieldforce_test",
        dbname="fieldforce_test",
    )
    previous_environment = {
        key: os.environ.get(key) for key in ("DATABASE_URL", "JWT_SECRET", "APP_ENV")
    }
    try:
        container.start()
        database_url = URL.create(
            "mysql+asyncmy",
            username="fieldforce_test",
            password="fieldforce_test",
            host=container.get_container_host_ip(),
            port=int(container.get_exposed_port(3306)),
            database="fieldforce_test",
        ).render_as_string(hide_password=False)
        os.environ.update(
            {
                "DATABASE_URL": database_url,
                "JWT_SECRET": "test-only-secret-that-is-long-enough-123456",
                "APP_ENV": "development",
            }
        )
        get_settings.cache_clear()
        get_engine.cache_clear()
        backend_dir = Path(__file__).resolve().parents[2]
        subprocess.run(
            [sys.executable, "-m", "alembic", "upgrade", "head"],
            cwd=backend_dir,
            env=os.environ.copy(),
            check=True,
        )
        yield database_url
    finally:
        get_engine.cache_clear()
        get_settings.cache_clear()
        for key, value in previous_environment.items():
            if value is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = value
        container.stop()


@pytest_asyncio.fixture(scope="session", loop_scope="session", autouse=True)
async def dispose_mysql_engine(mysql_database: str) -> AsyncIterator[None]:
    """Keep the async connection pool on one loop, then close it before the container."""
    yield
    await get_engine().dispose()
    get_engine.cache_clear()
    get_settings.cache_clear()
