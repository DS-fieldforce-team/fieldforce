from datetime import UTC, datetime, timedelta

import jwt
import pytest
from httpx import ASGITransport, AsyncClient, Response

from app.api.deps import get_user_repository
from app.core.config import Settings, get_settings
from app.core.security import create_access_token
from app.domain.enums import Role
from app.main import create_app
from tests.fakes import PASSWORD, FakeUserRepository, login_user

SECRET = "test-only-secret-that-is-long-enough-123456"
settings = Settings(jwt_secret=SECRET, dev_fake_role=None)


class Api:
    """The real app with a fake user repository, and helpers for the cookie."""

    def __init__(self, users: FakeUserRepository | None = None, config: Settings = settings):
        self.users = users or FakeUserRepository()
        app = create_app()
        app.dependency_overrides[get_settings] = lambda: config
        app.dependency_overrides[get_user_repository] = lambda: self.users
        self.client = AsyncClient(transport=ASGITransport(app), base_url="http://test")

    async def login(self, email: str = "usman@fieldforce.test", password: str = PASSWORD):
        return await self.client.post(
            "/api/auth/login", json={"email": email, "password": password}
        )

    async def get(self, path: str, token: str | None = None, **headers: str) -> Response:
        if token is not None:
            headers["Cookie"] = f"ff_access={token}"
        return await self.client.get(f"/api{path}", headers=headers)

    async def post(self, path: str, token: str | None = None, **headers: str) -> Response:
        if token is not None:
            headers["Cookie"] = f"ff_access={token}"
        return await self.client.post(f"/api{path}", headers=headers)


def token_from(response: Response) -> str:
    return response.cookies["ff_access"]


def good_token(user_id: int = 4, tv: int = 0) -> str:
    return create_access_token(user_id, tv, settings)[0]


def forge(**changes: object) -> str:
    now = datetime.now(UTC)
    claims: dict[str, object] = {
        "sub": "4", "tv": 0, "iat": now, "exp": now + timedelta(hours=8),
        "iss": settings.jwt_issuer, "aud": settings.jwt_audience,
    }  # fmt: skip
    claims.update(changes)
    return jwt.encode({k: v for k, v in claims.items() if v is not None}, SECRET, "HS256")


async def test_a1_login_sets_a_locked_down_cookie_and_no_token_in_the_body():
    response = await Api().login()
    assert response.status_code == 200
    cookie = response.headers["set-cookie"].lower()
    for part in (
        "ff_access=",
        "httponly",
        "secure",
        "samesite=strict",
        "path=/api",
        "max-age=28800",
    ):
        assert part in cookie
    body = response.json()
    assert body["user"] == {"id": 4, "fullName": "Usman Field", "role": "FieldStaff"}
    assert "expiresAt" in body
    assert token_from(response) not in response.text
    assert "token" not in response.text.lower()


async def test_a2_wrong_password_and_unknown_email_look_identical():
    api = Api()
    wrong = await api.login(password="wrong-password")
    unknown = await api.login(email="nobody@fieldforce.test")
    assert wrong.status_code == unknown.status_code == 401
    assert wrong.json() == unknown.json()
    assert wrong.json()["code"] == "INVALID_CREDENTIALS"
    assert "set-cookie" not in wrong.headers


async def test_a3_a_deactivated_user_cannot_log_in():
    api = Api(FakeUserRepository({4: login_user(is_active=False)}))
    response = await api.login()
    assert response.status_code == 401
    assert response.json()["code"] == "INVALID_CREDENTIALS"


@pytest.mark.parametrize(
    "body", [{}, {"email": "a@b.test"}, {"email": "a", "password": "x", "role": "Admin"}]
)
async def test_login_rejects_missing_or_unknown_fields(body):
    response = await Api().client.post("/api/auth/login", json=body)
    assert response.status_code == 400
    assert response.json()["code"] == "VALIDATION_FAILED"


async def test_a5_me_without_a_cookie_is_401():
    response = await Api().get("/auth/me")
    assert response.status_code == 401
    assert response.json()["code"] == "UNAUTHORIZED"


async def test_login_then_me_with_the_cookie_works():
    api = Api()
    token = token_from(await api.login())
    response = await api.get("/auth/me", token)
    assert response.status_code == 200
    assert response.json()["email"] == "usman@fieldforce.test"


async def test_a6_a_token_signed_with_another_secret_is_401():
    bad = jwt.encode({"sub": "4", "tv": 0}, "another-secret-that-is-long-enough-99999", "HS256")
    assert (await Api().get("/auth/me", bad)).status_code == 401


async def test_a7_a_token_with_alg_none_is_401():
    bad = jwt.encode({"sub": "4", "tv": 0}, key=None, algorithm="none")
    assert (await Api().get("/auth/me", bad)).status_code == 401


async def test_a8_an_expired_token_is_401():
    expired = forge(exp=datetime.now(UTC) - timedelta(minutes=2))
    assert (await Api().get("/auth/me", expired)).status_code == 401


@pytest.mark.parametrize("claim", ["aud", "iss"])
async def test_a9_a_wrong_audience_or_issuer_is_401(claim):
    assert (await Api().get("/auth/me", forge(**{claim: "other"}))).status_code == 401


async def test_a10_a_token_without_tv_is_401():
    assert (await Api().get("/auth/me", forge(tv=None))).status_code == 401


async def test_a11_after_logout_the_old_token_is_401():
    api = Api()
    token = token_from(await api.login())
    logout = await api.post("/auth/logout", token)
    assert logout.status_code == 204
    assert "ff_access=" in logout.headers["set-cookie"]
    assert "max-age=0" in logout.headers["set-cookie"].lower()
    assert (await api.get("/auth/me", token)).status_code == 401


async def test_a12_a_deactivated_user_loses_access_at_once():
    api = Api()
    token = token_from(await api.login())
    api.users.users[4] = api.users.users[4].model_copy(update={"is_active": False})
    assert (await api.get("/auth/me", token)).status_code == 401


async def test_a12_the_role_comes_from_the_database_not_the_token():
    api = Api()
    token = token_from(await api.login())
    api.users.users[4] = api.users.users[4].model_copy(update={"role": Role.ADMIN})
    assert (await api.get("/auth/me", token)).json()["role"] == "Admin"


async def test_a_token_for_a_user_that_no_longer_exists_is_401():
    assert (await Api().get("/auth/me", good_token(user_id=999))).status_code == 401


async def test_c6_a_valid_bearer_token_without_a_cookie_works():
    response = await Api().get("/auth/me", Authorization=f"Bearer {good_token()}")
    assert response.status_code == 200


async def test_c5_a_junk_bearer_header_beside_a_valid_cookie_is_401_never_a_fallback():
    response = await Api().get("/auth/me", good_token(), Authorization="Bearer junk")
    assert response.status_code == 401


@pytest.mark.parametrize("header", ["Basic abc", "Bearer", "Bearer ", "abc"])
async def test_a_malformed_authorization_header_is_401(header):
    response = await Api().get("/auth/me", good_token(), Authorization=header)
    assert response.status_code == 401


async def test_the_dev_stub_only_answers_a_request_with_no_token():
    config = Settings(jwt_secret=SECRET, dev_fake_role=Role.FIELD_STAFF)
    api = Api(config=config)
    assert (await api.get("/auth/me")).status_code == 200  # no token: the stub user
    assert (
        await api.get("/auth/me", "junk-token")
    ).status_code == 401  # a token is checked for real
