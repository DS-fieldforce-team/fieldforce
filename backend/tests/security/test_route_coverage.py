"""Z1 (docs/security-test-plan.md): every route except login and health needs a signed-in user.

The test walks the real route list (from the OpenAPI document) and calls each route with no
credentials, then with a junk token. A route added later without get_current_user answers
something other than 401 and fails here. It also fails if the walk finds too few routes, so it can
never pass by checking nothing.
"""

import re

import pytest
from httpx import ASGITransport, AsyncClient

from app.api.deps import get_user_repository
from app.core.config import Settings, get_settings
from app.main import create_app
from tests.fakes import FakeUserRepository

SECRET = "test-only-secret-that-is-long-enough-123456"

# The only routes open to someone who is not signed in. A new entry needs a reason.
PUBLIC = {
    "/api/auth/login": "this is how you sign in",
    "/api/auth/token": "development-only sign in for Swagger",
    "/api/health": "liveness for Docker",
    "/api/health/ready": "readiness for Docker",
}
CHANGING = {"POST", "PUT", "PATCH", "DELETE"}


def build_client() -> tuple[AsyncClient, dict[str, dict[str, object]]]:
    app = create_app()
    app.dependency_overrides[get_settings] = lambda: Settings(jwt_secret=SECRET)
    app.dependency_overrides[get_user_repository] = lambda: FakeUserRepository()
    client = AsyncClient(transport=ASGITransport(app), base_url="http://test")
    return client, app.openapi()["paths"]


def protected_routes(paths: dict[str, dict[str, object]]) -> list[tuple[str, str]]:
    return [
        (method.upper(), re.sub(r"\{[^}]+\}", "1", path))
        for path, operations in paths.items()
        if path not in PUBLIC
        for method in operations
        if method.upper() in CHANGING | {"GET", "HEAD"}
    ]


def test_the_public_list_only_names_routes_that_exist():
    _, paths = build_client()
    assert set(PUBLIC) <= set(paths), set(PUBLIC) - set(paths)


@pytest.mark.parametrize(
    "headers", [{}, {"Authorization": "Bearer not.a.token"}], ids=["none", "junk"]
)
async def test_z1_every_route_except_login_and_health_needs_a_signed_in_user(headers):
    client, paths = build_client()
    routes = protected_routes(paths)
    assert len(routes) >= 7, routes  # me, logout and the five job actions, at least
    for method, url in routes:
        response = await client.request(method, url, headers=headers)
        assert response.status_code == 401, f"{method} {url} answered {response.status_code}"
