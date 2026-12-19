from httpx import ASGITransport, AsyncClient

from app.api.deps import get_user_repository
from app.core.config import Settings, get_settings
from app.core.security import create_access_token
from app.main import create_app
from tests.fakes import FakeUserRepository

settings = Settings(jwt_secret="test-only-secret-that-is-long-enough-123456")


async def call_me(token: str | None):
    app = create_app()
    app.dependency_overrides[get_settings] = lambda: settings
    app.dependency_overrides[get_user_repository] = lambda: FakeUserRepository()
    headers = {} if token is None else {"Authorization": f"Bearer {token}"}
    async with AsyncClient(transport=ASGITransport(app), base_url="http://test") as client:
        return await client.get("/api/auth/me", headers=headers)


async def test_me_returns_the_user_in_contract_shape():
    token, _ = create_access_token(4, 0, settings)
    response = await call_me(token)
    assert response.json() == {
        "id": 4,
        "fullName": "Usman Field",
        "email": "usman@fieldforce.test",
        "role": "FieldStaff",
        "mustChangePassword": False,
    }


async def test_me_without_a_user_is_problem_details():
    response = await call_me(None)
    assert response.status_code == 401
    assert response.headers["content-type"] == "application/problem+json"
    assert response.json()["code"] == "UNAUTHORIZED"
