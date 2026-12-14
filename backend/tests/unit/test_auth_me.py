from httpx import ASGITransport, AsyncClient

from app.api.deps import get_user_repository
from app.core.config import Settings, get_settings
from app.domain.enums import Role
from app.main import create_app
from app.repositories.base import CurrentUser


class FakeUsers:
    async def first_active_by_role(self, role: Role) -> CurrentUser:
        return CurrentUser(
            id=2, full_name="Sana Planner", email="planner@fieldforce.test", role=role
        )


async def call_me(fake_role: Role | None):
    app = create_app()
    app.dependency_overrides[get_settings] = lambda: Settings(dev_fake_role=fake_role)
    app.dependency_overrides[get_user_repository] = FakeUsers
    async with AsyncClient(transport=ASGITransport(app), base_url="http://test") as client:
        return await client.get("/api/auth/me")


async def test_me_returns_the_user_in_contract_shape():
    response = await call_me(Role.PLANNER)
    assert response.json() == {
        "id": 2,
        "fullName": "Sana Planner",
        "email": "planner@fieldforce.test",
        "role": "Planner",
    }


async def test_me_without_a_user_is_problem_details():
    response = await call_me(None)
    assert response.status_code == 401
    assert response.headers["content-type"] == "application/problem+json"
    assert response.json()["code"] == "UNAUTHORIZED"
