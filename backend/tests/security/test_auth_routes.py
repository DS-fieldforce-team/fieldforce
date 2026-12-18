import logging
import re
from datetime import UTC, datetime, timedelta

import jwt
import pytest
from httpx import ASGITransport, AsyncClient, Response

from app.api.deps import get_user_repository
from app.core.config import Settings, get_settings
from app.core.csrf import make_csrf_token
from app.core.security import create_access_token
from app.domain.enums import Role
from app.main import create_app
from tests.fakes import PASSWORD, FakeUserRepository, login_user

SECRET = "test-only-secret-that-is-long-enough-123456"
settings = Settings(jwt_secret=SECRET)


class Api:
    """The real app with a fake user repository, and helpers for the cookie."""

    def __init__(self, users: FakeUserRepository | None = None, config: Settings = settings):
        self.users = users or FakeUserRepository()
        app = create_app()
        app.dependency_overrides[get_settings] = lambda: config
        app.dependency_overrides[get_user_repository] = lambda: self.users
        self.app = app
        self.client = AsyncClient(transport=ASGITransport(app), base_url="http://test")

    async def login(
        self,
        email: str = "usman@fieldforce.test",
        password: str = PASSWORD,
        origin: str | None = None,
    ) -> Response:
        headers = {} if origin is None else {"Origin": origin}
        return await self.client.post(
            "/api/auth/login", json={"email": email, "password": password}, headers=headers
        )

    async def get(self, path: str, token: str | None = None, **headers: str) -> Response:
        if token is not None:
            headers["Cookie"] = f"ff_access={token}"
        return await self.client.get(f"/api{path}", headers=headers)

    async def post(
        self,
        path: str,
        token: str | None = None,
        cookie_csrf: str | None = None,
        header_csrf: str | None = None,
        **headers: str,
    ) -> Response:
        cookies = []
        if token is not None:
            cookies.append(f"ff_access={token}")
        if cookie_csrf is not None:
            cookies.append(f"XSRF-TOKEN={cookie_csrf}")
        if cookies:
            headers["Cookie"] = "; ".join(cookies)
        if header_csrf is not None:
            headers["X-XSRF-TOKEN"] = header_csrf
        return await self.client.post(f"/api{path}", headers=headers)

    async def session(self) -> tuple[str, str]:
        """Log in and return the access token and the CSRF token, as a browser would hold them."""
        response = await self.login()
        return response.cookies["ff_access"], response.cookies["XSRF-TOKEN"]


def without_correlation_id(response: Response) -> dict[str, object]:
    """The error body minus the per-request id, which differs by design."""
    return {k: v for k, v in response.json().items() if k != "correlationId"}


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
    assert without_correlation_id(wrong) == without_correlation_id(unknown)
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


@pytest.mark.xfail(
    strict=True, reason="login rate limit not built yet (#41): remove this mark then"
)
async def test_a4_the_sixth_login_in_a_minute_is_429():
    api = Api()
    responses = [await api.login(password="wrong-password-1") for _ in range(6)]  # noqa: S106
    assert [r.status_code for r in responses[:5]] == [401] * 5
    assert responses[5].status_code == 429
    assert responses[5].json()["code"] == "RATE_LIMITED"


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
    token, csrf = await api.session()
    logout = await api.post("/auth/logout", token, csrf, csrf)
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


async def test_a15_a_request_with_no_token_and_no_cookie_is_401():
    api = Api()
    assert (await api.get("/auth/me")).status_code == 401
    assert (await api.get("/jobs/1")).status_code in {401, 404, 405}


# --- CSRF (security-test-plan C1-C8) ---


async def test_login_and_me_issue_a_readable_xsrf_cookie():
    api = Api()
    login = await api.login()
    cookie = next(c for c in login.headers.get_list("set-cookie") if c.startswith("XSRF-TOKEN="))
    assert "httponly" not in cookie.lower()  # the app must be able to read it
    for part in ("secure", "samesite=strict", "path=/"):
        assert part in cookie.lower()
    me = await api.get("/auth/me", login.cookies["ff_access"])
    assert "XSRF-TOKEN=" in me.headers["set-cookie"]


async def test_c1_a_cookie_request_without_the_header_is_400():
    api = Api()
    token, csrf = await api.session()
    response = await api.post("/auth/logout", token, cookie_csrf=csrf)
    assert response.status_code == 400
    assert response.json()["code"] == "CSRF_FAILED"
    assert (await api.get("/auth/me", token)).status_code == 200  # nothing happened


async def test_c2_a_header_that_differs_from_the_cookie_is_400():
    api = Api()
    token, csrf = await api.session()
    other = await Api().session()
    response = await api.post("/auth/logout", token, cookie_csrf=csrf, header_csrf=other[1])
    assert response.status_code == 400
    assert response.json()["code"] == "CSRF_FAILED"


@pytest.mark.parametrize("forged", ["abc.def", "no-dot-at-all", "a" * 43 + "." + "0" * 64, "."])
async def test_c3_a_forged_token_is_400_even_when_header_equals_cookie(forged):
    api = Api()
    token, _ = await api.session()
    response = await api.post("/auth/logout", token, cookie_csrf=forged, header_csrf=forged)
    assert response.status_code == 400
    assert response.json()["code"] == "CSRF_FAILED"


async def test_c3_a_valid_token_made_for_another_user_is_400():
    api = Api(FakeUserRepository({4: login_user(4), 5: login_user(5)}))
    token_for_4 = good_token(user_id=4)
    csrf_for_5 = make_csrf_token(5, settings)
    response = await api.post("/auth/logout", token_for_4, csrf_for_5, csrf_for_5)
    assert response.status_code == 400


async def test_c4_the_right_cookie_and_header_are_accepted():
    api = Api()
    token, csrf = await api.session()
    assert (await api.post("/auth/logout", token, csrf, csrf)).status_code == 204


async def test_c7_logout_without_the_header_is_400():
    api = Api()
    token, csrf = await api.session()
    assert (await api.post("/auth/logout", token, csrf)).status_code == 400


async def test_c6_a_bearer_request_needs_no_csrf_header():
    response = await Api().post("/auth/logout", Authorization=f"Bearer {good_token()}")
    assert response.status_code == 204


async def test_a_job_route_also_needs_the_header_for_a_cookie_request():
    api = Api()
    token, csrf = await api.session()
    response = await api.post("/jobs/1/start", token, cookie_csrf=csrf)
    assert response.status_code == 400
    assert response.json()["code"] == "CSRF_FAILED"


async def test_a_bad_token_is_401_not_400_even_without_the_header():
    response = await Api().post("/jobs/1/start", "not-a-token")
    assert response.status_code == 401


async def test_a_request_with_no_credentials_is_401_not_a_csrf_case():
    response = await Api().post("/auth/logout")  # nothing to forge: refused as not signed in
    assert response.status_code == 401


async def test_logout_clears_the_xsrf_cookie_too():
    api = Api()
    token, csrf = await api.session()
    logout = await api.post("/auth/logout", token, csrf, csrf)
    cleared = " ".join(logout.headers.get_list("set-cookie")).lower()
    assert "xsrf-token=" in cleared
    assert cleared.count("max-age=0") == 2


# --- Origin check: a browser says which site a request came from (login CSRF) ---


async def test_login_from_our_own_site_is_allowed():
    response = await Api().login(origin="http://test")  # the test client's host is "test"
    assert response.status_code == 200


async def test_login_with_no_origin_is_allowed():
    assert (await Api().login()).status_code == 200  # curl, Swagger, scripts


@pytest.mark.parametrize(
    "origin", ["https://evil.example", "http://test:9999", "http://test.evil.example", "null"]
)
async def test_c10_login_from_another_site_is_refused_and_sets_no_cookie(origin):
    response = await Api().login(origin=origin)
    assert response.status_code == 400
    assert response.json()["code"] == "CSRF_FAILED"
    assert "set-cookie" not in response.headers


async def test_the_origin_comparison_ignores_letter_case():
    assert (await Api().login(origin="HTTP://TEST")).status_code == 200


async def test_c11_a_cookie_request_from_another_site_is_refused_even_with_a_valid_token_pair():
    api = Api()
    token, csrf = await api.session()
    response = await api.post("/auth/logout", token, csrf, csrf, Origin="https://evil.example")
    assert response.status_code == 400
    assert response.json()["code"] == "CSRF_FAILED"
    assert (await api.get("/auth/me", token)).status_code == 200


async def test_a_cookie_request_from_our_own_site_is_allowed():
    api = Api()
    token, csrf = await api.session()
    assert (
        await api.post("/auth/logout", token, csrf, csrf, Origin="http://test")
    ).status_code == 204


# Public routes that check a password and need no cookie to exist yet. /auth/token sets no cookie.
LOGIN_PATHS = {"/api/auth/login", "/api/auth/token"}


async def test_c8_every_state_changing_route_except_login_refuses_a_cookie_request_without_csrf():
    """Walks the real route list (from the OpenAPI document) and tries each one.

    A route added later without verify_csrf makes this fail. It also fails if the walk finds
    nothing, so it can never pass by checking zero routes.
    """
    api = Api()
    token, _ = await api.session()
    paths = api.app.openapi()["paths"]
    tried = []
    for path, operations in paths.items():
        for method in operations:
            if method.upper() not in {"POST", "PUT", "PATCH", "DELETE"} or path in LOGIN_PATHS:
                continue
            url = re.sub(r"\{[^}]+\}", "1", path)
            response = await api.client.request(
                method, url, headers={"Cookie": f"ff_access={token}"}
            )
            assert response.status_code == 400, f"{method.upper()} {path} did not check CSRF"
            assert response.json()["code"] == "CSRF_FAILED", f"{method.upper()} {path}"
            tried.append(f"{method.upper()} {path}")
    assert len(tried) >= 6, tried  # logout + the five job actions, at least


# --- the development-only token route (A14) ---------------------------------------------------


async def get_dev_token(
    api: Api, username: str = "usman@fieldforce.test", password: str = PASSWORD
):
    return await api.client.post(
        "/api/auth/token", data={"username": username, "password": password}
    )


async def test_a16_the_dev_token_route_gives_a_bearer_token_and_sets_no_cookie():
    api = Api()
    response = await get_dev_token(api)
    assert response.status_code == 200
    body = response.json()
    assert body["token_type"] == "bearer"
    assert "set-cookie" not in response.headers
    me = await api.client.get(
        "/api/auth/me", headers={"Authorization": f"Bearer {body['access_token']}"}
    )
    assert me.status_code == 200
    assert me.json()["email"] == "usman@fieldforce.test"


async def test_a16_the_dev_token_route_refuses_a_wrong_password_and_an_unknown_email():
    api = Api()
    wrong = await get_dev_token(api, password="not-the-password")  # noqa: S106
    unknown = await get_dev_token(api, username="nobody@fieldforce.test")
    assert wrong.status_code == unknown.status_code == 401
    assert without_correlation_id(wrong) == without_correlation_id(unknown)


async def test_a16_the_dev_token_route_refuses_a_deactivated_user():
    api = Api()
    api.users.users[4] = api.users.users[4].model_copy(update={"is_active": False})
    assert (await get_dev_token(api)).status_code == 401


async def test_a16_the_dev_token_route_refuses_a_huge_password_without_hashing_it():
    response = await get_dev_token(Api(), password="x" * 5000)
    assert response.status_code == 400


async def test_a16_swagger_shows_a_login_form_that_points_at_the_token_route():
    schemes = Api().app.openapi()["components"]["securitySchemes"]
    flow = next(iter(schemes.values()))["flows"]["password"]
    assert flow["tokenUrl"] == "/api/auth/token"


def production_app(monkeypatch):
    """The real app built with APP_ENV=production."""
    config = Settings(jwt_secret=SECRET, app_env="production")
    monkeypatch.setattr("app.main.get_settings", lambda: config)
    return create_app()


def test_a14_in_production_the_token_route_does_not_exist(monkeypatch):
    app = production_app(monkeypatch)
    paths = app.openapi()["paths"]
    assert "/api/auth/token" not in paths
    assert "/api/auth/login" in paths  # the real login is still there


async def test_a14_in_production_a_request_to_the_token_route_is_404(monkeypatch):
    app = production_app(monkeypatch)
    client = AsyncClient(transport=ASGITransport(app), base_url="http://test")
    response = await client.post("/api/auth/token", data={"username": "a", "password": "b"})
    assert response.status_code == 404


async def test_a17_no_log_line_contains_a_token_a_cookie_or_a_password(caplog):
    caplog.set_level(logging.DEBUG)
    api = Api()
    login = await api.login()
    cookie_token = login.cookies["ff_access"]
    xsrf = login.cookies["XSRF-TOKEN"]
    bearer = (await get_dev_token(api)).json()["access_token"]
    await api.get("/auth/me", cookie_token)
    await api.client.get("/api/auth/me", headers={"Authorization": f"Bearer {bearer}"})
    await api.client.get("/api/auth/me", headers={"Authorization": "Bearer not.a.token"})
    await api.post("/auth/logout", cookie_token, xsrf, xsrf)
    await api.login(password="a-wrong-password-9")  # noqa: S106
    logged = caplog.text
    for secret in (cookie_token, xsrf, bearer, PASSWORD, "a-wrong-password-9", "not.a.token"):
        assert secret not in logged
