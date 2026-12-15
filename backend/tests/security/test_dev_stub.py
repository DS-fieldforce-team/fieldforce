import pytest
from pydantic import ValidationError
from starlette.requests import Request

from app.api.deps import get_current_user, require_role
from app.core.config import PLACEHOLDER_SECRET, Settings
from app.domain.enums import Role
from app.domain.exceptions import ForbiddenError, UnauthorizedError
from app.repositories.base import CurrentUser


def bare_request() -> Request:
    """A request that carries no token at all."""
    return Request({"type": "http", "headers": []})


class FakeUsers:
    async def first_active_by_role(self, role: Role) -> CurrentUser:
        return CurrentUser(id=1, full_name="Test User", email="test@fieldforce.test", role=role)


@pytest.mark.parametrize("secret", ["short", PLACEHOLDER_SECRET])
def test_app_refuses_to_start_with_a_weak_jwt_secret(secret):
    with pytest.raises(ValidationError):
        Settings(jwt_secret=secret)


def test_an_unset_app_env_means_production_so_a_forgotten_setting_is_safe(monkeypatch):
    monkeypatch.delenv("APP_ENV")
    settings = Settings(_env_file=None)
    assert settings.app_env == "production"


def test_fake_role_is_refused_in_production():
    with pytest.raises(ValidationError):
        Settings(app_env="production", dev_fake_role=Role.ADMIN)


async def test_no_fake_role_means_not_logged_in():
    with pytest.raises(UnauthorizedError):
        await get_current_user(bare_request(), Settings(dev_fake_role=None), FakeUsers())


async def test_stub_user_is_still_role_checked():
    user = await get_current_user(
        bare_request(), Settings(dev_fake_role=Role.FIELD_STAFF), FakeUsers()
    )
    with pytest.raises(ForbiddenError):
        require_role(Role.ADMIN)(user)
