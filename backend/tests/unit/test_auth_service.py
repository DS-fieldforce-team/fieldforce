import pytest

from app.core import security
from app.core.config import Settings
from app.core.security import DUMMY_HASH, decode_access_token, verify_password
from app.domain.exceptions import InvalidCredentialsError
from app.services.auth_service import AuthService
from tests.fakes import PASSWORD, FakeUserRepository, hash_for_tests, login_user

settings = Settings()


def service(users: FakeUserRepository | None = None) -> tuple[AuthService, FakeUserRepository]:
    users = users or FakeUserRepository()
    return AuthService(users, settings), users


async def test_login_with_the_right_password_returns_a_token_for_that_user():
    auth, _ = service()
    result = await auth.login("usman@fieldforce.test", PASSWORD)
    claims = decode_access_token(result.token, settings)
    assert (claims.user_id, claims.token_version) == (4, 0)
    assert result.user.full_name == "Usman Field"


async def test_the_email_is_trimmed():
    auth, _ = service()
    assert await auth.login("  usman@fieldforce.test ", PASSWORD)


@pytest.mark.parametrize(
    ("email", "password"),
    [
        ("usman@fieldforce.test", "wrong-password"),
        ("nobody@fieldforce.test", PASSWORD),
        ("usman@fieldforce.test", "x" * 100),  # longer than bcrypt's 72 bytes
    ],
)
async def test_every_failure_is_the_same_error(email, password):
    auth, _ = service()
    with pytest.raises(InvalidCredentialsError) as error:
        await auth.login(email, password)
    assert error.value.detail == "Wrong email or password"


async def test_a_deactivated_user_cannot_log_in_even_with_the_right_password():
    auth, _ = service(FakeUserRepository({4: login_user(is_active=False)}))
    with pytest.raises(InvalidCredentialsError):
        await auth.login("usman@fieldforce.test", PASSWORD)


async def test_an_unknown_email_still_runs_a_bcrypt_check(monkeypatch):
    checked: list[str] = []
    real = security.verify_password

    async def spy(password: str, password_hash: str) -> bool:
        checked.append(password_hash)
        return await real(password, password_hash)

    monkeypatch.setattr("app.services.auth_service.verify_password", spy)
    auth, _ = service()
    with pytest.raises(InvalidCredentialsError):
        await auth.login("nobody@fieldforce.test", PASSWORD)
    assert checked == [DUMMY_HASH]


async def test_logout_bumps_token_version():
    auth, users = service()
    await auth.logout(4)
    assert users.users[4].token_version == 1


async def test_verify_password():
    good = hash_for_tests(PASSWORD)
    assert await verify_password(PASSWORD, good)
    assert not await verify_password("wrong", good)
    assert not await verify_password("x" * 100, good)  # over bcrypt's 72 bytes: no crash
    assert not await verify_password(PASSWORD, "not-a-hash")


async def test_the_dummy_hash_is_a_real_bcrypt_hash_that_matches_nothing():
    assert DUMMY_HASH.startswith("$2b$12$")
    assert not await verify_password(PASSWORD, DUMMY_HASH)
