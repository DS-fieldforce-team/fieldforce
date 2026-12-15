from collections.abc import AsyncIterator, Callable

from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncConnection

from app.core.config import Settings, get_settings
from app.db.engine import get_engine
from app.domain.enums import Role
from app.domain.exceptions import ForbiddenError, UnauthorizedError
from app.repositories.base import CurrentUser, UserRepository
from app.repositories.sql_job_status import SqlJobStatusRepository
from app.repositories.sql_users import SqlUserRepository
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


async def get_current_user(
    settings: Settings = Depends(get_settings),
    users: UserRepository = Depends(get_user_repository),
) -> CurrentUser:
    """STUB until real JWT login lands: the first seeded user with DEV_FAKE_ROLE.

    Routes depend on this name and return type, so they will not change.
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
