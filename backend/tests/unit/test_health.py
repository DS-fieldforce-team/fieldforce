import pytest
from httpx import ASGITransport, AsyncClient

from app.main import create_app


@pytest.fixture
async def client():
    async with AsyncClient(transport=ASGITransport(create_app()), base_url="http://test") as c:
        yield c


async def test_health_is_ok(client):
    response = await client.get("/api/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


async def test_ready_is_503_without_database(client):
    response = await client.get("/api/health/ready")
    assert response.status_code == 503
