"""POST /auth/change-password: a user replaces their own password (#198)."""

from httpx import Response

from tests.fakes import PASSWORD
from tests.security.test_auth_routes import Api

NEW_PASSWORD = "A-Brand-New-Pass-2"  # noqa: S105 - a test password


async def change(
    api: Api,
    token: str,
    csrf: str,
    current: str = PASSWORD,
    new: str = NEW_PASSWORD,
    with_csrf: bool = True,
) -> Response:
    headers = {"Cookie": f"ff_access={token}; XSRF-TOKEN={csrf}"}
    if with_csrf:
        headers["X-XSRF-TOKEN"] = csrf
    return await api.client.post(
        "/api/auth/change-password",
        json={"currentPassword": current, "newPassword": new},
        headers=headers,
    )


async def test_the_new_password_works_and_the_old_one_does_not():
    api = Api()
    token, csrf = await api.session()
    assert (await change(api, token, csrf)).status_code == 200
    assert (await api.login(password=NEW_PASSWORD)).status_code == 200
    assert (await api.login(password=PASSWORD)).status_code == 401


async def test_the_old_token_stops_working_and_the_response_sets_a_fresh_one():
    api = Api()
    token, csrf = await api.session()
    response = await change(api, token, csrf)
    assert "ff_access=" in response.headers["set-cookie"]
    fresh = response.cookies["ff_access"]
    assert fresh != token
    assert (await api.get("/auth/me", token)).status_code == 401
    assert (await api.get("/auth/me", fresh)).status_code == 200


async def test_a_wrong_current_password_is_400_on_that_field_not_401():
    api = Api()
    token, csrf = await api.session()
    response = await change(api, token, csrf, current="Not-The-Password-9")
    assert response.status_code == 400
    assert response.json()["errors"] == {"currentPassword": ["The current password is wrong."]}
    assert (await api.get("/auth/me", token)).status_code == 200  # the session is untouched


async def test_a_short_new_password_is_rejected():
    api = Api()
    token, csrf = await api.session()
    assert (await change(api, token, csrf, new="short")).status_code == 400


async def test_reusing_the_current_password_is_rejected():
    api = Api()
    token, csrf = await api.session()
    assert (await change(api, token, csrf, new=PASSWORD)).status_code == 400


async def test_it_needs_the_csrf_header():
    api = Api()
    token, csrf = await api.session()
    assert (await change(api, token, csrf, with_csrf=False)).status_code == 400


async def test_it_needs_a_login():
    response = await Api().client.post(
        "/api/auth/change-password",
        json={"currentPassword": PASSWORD, "newPassword": NEW_PASSWORD},
    )
    assert response.status_code == 401


async def test_changing_the_password_clears_the_must_change_flag():
    api = Api()
    api.users.users[4] = api.users.users[4].model_copy(update={"must_change_password": True})
    token, csrf = await api.session()
    assert (await api.get("/auth/me", token)).json()["mustChangePassword"] is True
    fresh = (await change(api, token, csrf)).cookies["ff_access"]
    assert (await api.get("/auth/me", fresh)).json()["mustChangePassword"] is False
