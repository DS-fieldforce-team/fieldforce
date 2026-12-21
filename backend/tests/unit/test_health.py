import pytest
from httpx import ASGITransport, AsyncClient
from structlog.testing import capture_logs

from app.main import create_app


@pytest.fixture
async def client():
    async with AsyncClient(transport=ASGITransport(create_app()), base_url="http://test") as c:
        yield c


async def test_health_is_ok(client):
    response = await client.get("/api/health")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert isinstance(body["version"], str) and body["version"]


async def test_ready_is_503_without_database(client):
    response = await client.get("/api/health/ready")
    assert response.status_code == 503


async def test_ready_is_ok_when_the_database_answers(client, monkeypatch):
    async def answers() -> None:
        return None

    monkeypatch.setattr("app.api.routes.health.ping_database", answers)
    response = await client.get("/api/health/ready")
    assert (response.status_code, response.json()) == (200, {"status": "ok"})


async def test_a_failed_ping_is_503_and_leaks_nothing(client, monkeypatch):
    dsn = "mysql+asyncmy://root:hunter2@db-host:3306/fieldforce"

    async def down() -> None:
        raise ConnectionError(f"Can't connect to {dsn}")

    monkeypatch.setattr("app.api.routes.health.ping_database", down)
    with capture_logs() as logs:
        response = await client.get("/api/health/ready")
    assert (response.status_code, response.json()) == (503, {"status": "unavailable"})
    assert "hunter2" not in response.text
    assert [(line["event"], line["log_level"]) for line in logs][0] == (
        "Database is not reachable",
        "warning",
    )
    assert "hunter2" not in str(logs)
    assert "exc_info" not in logs[0]
