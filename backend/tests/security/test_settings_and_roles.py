import pytest
from pydantic import ValidationError
from starlette.requests import Request

from app.api.deps import get_current_user, require_role
from app.core.config import PLACEHOLDER_SECRET, Settings
from app.domain.enums import Role
from app.domain.exceptions import ForbiddenError, UnauthorizedError
from app.repositories.base import CurrentUser
from tests.fakes import FakeUserRepository


@pytest.mark.parametrize("secret", ["short", PLACEHOLDER_SECRET])
def test_a13_the_app_refuses_to_start_with_a_weak_jwt_secret(secret):
    with pytest.raises(ValidationError):
        Settings(jwt_secret=secret)


async def test_a_request_with_no_token_is_never_logged_in_as_anyone():
    request = Request({"type": "http", "headers": []})
    with pytest.raises(UnauthorizedError):
        await get_current_user(request, Settings(app_env="development"), FakeUserRepository())


def test_the_old_dev_stub_setting_is_gone(monkeypatch):
    monkeypatch.setenv("DEV_FAKE_ROLE", "Admin")
    assert not hasattr(Settings(_env_file=None), "dev_fake_role")


def test_a_field_staff_user_is_refused_by_an_admin_only_route():
    user = CurrentUser(
        id=4, full_name="Usman", email="usman@fieldforce.test", role=Role.FIELD_STAFF
    )
    with pytest.raises(ForbiddenError):
        require_role(Role.ADMIN)(user)
