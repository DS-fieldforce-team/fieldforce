from collections.abc import AsyncIterator, Callable

from fastapi import Depends, Request
from sqlalchemy.ext.asyncio import AsyncConnection

from app.core.config import Settings, get_settings
from app.core.security import ACCESS_COOKIE, decode_access_token
from app.db.engine import get_engine
from app.domain.enums import Role
from app.domain.exceptions import ForbiddenError, UnauthorizedError
from app.repositories.base import CurrentUser, UserRepository
from app.repositories.sql_job_status import SqlJobStatusRepository
from app.repositories.sql_users import SqlUserRepository
from app.services.auth_service import AuthService
from app.services.job_service import JobService


async def get_db() -> AsyncIterator[AsyncConnection]:
    """One pooled connection per request."""
    async with get_engine().connect() as conn:
        yield conn


def get_user_repository(conn: AsyncConnection = Depends(get_db)) -> UserRepository:
    """The repository routes get; tests override this with a fake."""
    return SqlUserRepository(conn)


def get_job_service(conn: AsyncConnection = Depends(get_db)) -> JobService:
    """The job service routes get; tests override this with one built on fakes."""
    return JobService(SqlJobStatusRepository(conn))


def get_auth_service(
    settings: Settings = Depends(get_settings),
    users: UserRepository = Depends(get_user_repository),
) -> AuthService:
    """The auth service routes get; tests override this or the repository under it."""
    return AuthService(users, settings)


def _token_from(request: Request) -> str | None:
    """The token the request carries, or None if it carries none.

    An Authorization header wins and the cookie is then ignored; without one, the cookie is used.
    Never both: a junk header next to a valid cookie must not fall back to the cookie.
    """
    header = request.headers.get("authorization")
    if header is not None:
        scheme, _, value = header.partition(" ")
        if scheme.lower() != "bearer" or not value.strip():
            raise UnauthorizedError()
        return value.strip()
    return request.cookies.get(ACCESS_COOKIE)


async def get_current_user(
    request: Request,
    settings: Settings = Depends(get_settings),
    users: UserRepository = Depends(get_user_repository),
) -> CurrentUser:
    """The logged-in user. The role, active flag and token_version come from the database."""
    token = _token_from(request)
    if token is None:
        return await _dev_stub_user(settings, users)
    claims = decode_access_token(token, settings)
    user = await users.get_auth_user(claims.user_id)
    if user is None or not user.is_active or user.token_version != claims.token_version:
        raise UnauthorizedError()
    return CurrentUser.model_validate(user.model_dump(include=set(CurrentUser.model_fields)))


async def _dev_stub_user(settings: Settings, users: UserRepository) -> CurrentUser:
    """Development only, and only for a request with no token: the first user with DEV_FAKE_ROLE.

    Settings refuses to start in production with DEV_FAKE_ROLE set; the check here repeats it.
    """
    if settings.app_env == "development" and settings.dev_fake_role is not None:
        user = await users.first_active_by_role(settings.dev_fake_role)
        if user is not None:
            return user
    raise UnauthorizedError()


def require_role(*roles: Role) -> Callable[..., CurrentUser]:
    """Allow only these roles."""

    def check(user: CurrentUser = Depends(get_current_user)) -> CurrentUser:
        if user.role not in roles:
            raise ForbiddenError()
        return user

    return check
