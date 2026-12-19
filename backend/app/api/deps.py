import hmac
from collections.abc import AsyncIterator, Callable

import structlog
from fastapi import Depends, Request
from fastapi.security import HTTPBearer, OAuth2PasswordBearer
from sqlalchemy.ext.asyncio import AsyncConnection

from app.core.config import Settings, get_settings
from app.core.csrf import CSRF_COOKIE as CSRF_COOKIE_NAME
from app.core.csrf import CSRF_HEADER, csrf_token_is_valid, origin_is_ours
from app.core.security import ACCESS_COOKIE, decode_access_token
from app.db.engine import get_engine
from app.domain.enums import Role
from app.domain.exceptions import CsrfError, ForbiddenError, UnauthorizedError
from app.repositories.base import (
    CurrentUser,
    CustomerRepository,
    DashboardRepository,
    DutyRepository,
    JobRepository,
    JobStatusRepository,
    LocationRepository,
    SiteRepository,
    UserRepository,
)
from app.repositories.sql_customers import SqlCustomerRepository
from app.repositories.sql_dashboard import SqlDashboardRepository
from app.repositories.sql_duty import SqlDutyRepository
from app.repositories.sql_job_status import SqlJobStatusRepository
from app.repositories.sql_jobs import SqlJobRepository
from app.repositories.sql_location import SqlLocationRepository
from app.repositories.sql_sites import SqlSiteRepository
from app.repositories.sql_users import SqlUserRepository
from app.services.auth_service import AuthService
from app.services.customer_service import CustomerService
from app.services.dashboard_service import DashboardService
from app.services.duty_service import DutyService
from app.services.job_crud_service import JobCrudService
from app.services.job_query_service import JobQueryService
from app.services.job_service import JobService
from app.services.location_service import LocationService
from app.services.site_service import SiteService
from app.services.user_service import UserService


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


def get_job_crud_service(conn: AsyncConnection = Depends(get_db)) -> JobCrudService:
    """The job CRUD service routes get."""
    jobs: JobRepository = SqlJobRepository(conn)
    statuses: JobStatusRepository = SqlJobStatusRepository(conn)
    return JobCrudService(jobs, statuses)


def get_job_query_service(conn: AsyncConnection = Depends(get_db)) -> JobQueryService:
    """The planner query service routes get."""
    jobs: JobRepository = SqlJobRepository(conn)
    return JobQueryService(jobs)


def get_customer_service(conn: AsyncConnection = Depends(get_db)) -> CustomerService:
    """The customer service routes get."""
    customers: CustomerRepository = SqlCustomerRepository(conn)
    return CustomerService(customers)


def get_site_service(conn: AsyncConnection = Depends(get_db)) -> SiteService:
    """The site service routes get."""
    sites: SiteRepository = SqlSiteRepository(conn)
    return SiteService(sites)


def get_dashboard_service(conn: AsyncConnection = Depends(get_db)) -> DashboardService:
    """The dashboard service routes get; tests override it with a fake and a fixed clock."""
    dashboard: DashboardRepository = SqlDashboardRepository(conn)
    return DashboardService(dashboard)


def get_duty_service(conn: AsyncConnection = Depends(get_db)) -> DutyService:
    """The duty service routes get."""
    duty: DutyRepository = SqlDutyRepository(conn)
    return DutyService(duty)


def get_location_service(conn: AsyncConnection = Depends(get_db)) -> LocationService:
    """The location service routes get."""
    locations: LocationRepository = SqlLocationRepository(conn)
    return LocationService(locations)


def get_user_service(users: UserRepository = Depends(get_user_repository)) -> UserService:
    """The user-management service routes get."""
    return UserService(users)


def get_auth_service(
    settings: Settings = Depends(get_settings),
    users: UserRepository = Depends(get_user_repository),
) -> AuthService:
    """The auth service routes get; tests override this or the repository under it."""
    return AuthService(users, settings)


def _swagger_scheme() -> OAuth2PasswordBearer | HTTPBearer:
    """What Swagger's Authorize button shows. It describes the API; _token_from reads the token.

    In development the button logs in through /auth/token. Without that route (production) it asks
    for a pasted Bearer token instead.
    """
    if get_settings().app_env == "development":
        return OAuth2PasswordBearer(tokenUrl="/api/auth/token", auto_error=False)
    return HTTPBearer(auto_error=False)


_swagger_auth = _swagger_scheme()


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
    _swagger: object = Depends(_swagger_auth),
) -> CurrentUser:
    """The logged-in user. The role, active flag and token_version come from the database."""
    token = _token_from(request)
    if token is None:
        raise UnauthorizedError()
    claims = decode_access_token(token, settings)
    user = await users.get_auth_user(claims.user_id)
    if user is None or not user.is_active or user.token_version != claims.token_version:
        raise UnauthorizedError()
    structlog.contextvars.bind_contextvars(userId=user.id)  # every later log line names the user
    return CurrentUser.model_validate(user.model_dump(include=set(CurrentUser.model_fields)))


SAFE_METHODS = {"GET", "HEAD", "OPTIONS"}


def verify_origin(request: Request) -> None:
    """Refuse a change request that a browser says came from another website.

    A request without an Origin header (curl, Swagger, scripts) is not a cross-site browser
    request and passes.
    """
    if request.method in SAFE_METHODS:
        return
    origin = request.headers.get("origin")
    if origin is not None and not origin_is_ours(origin, request.headers.get("host", "")):
        raise CsrfError("This request came from another website.")


async def verify_csrf(
    request: Request,
    user: CurrentUser = Depends(get_current_user),
    settings: Settings = Depends(get_settings),
) -> None:
    """Refuse a change request that was not made by our own page.

    Only a request logged in by cookie needs it. A request with an Authorization header
    (Swagger, scripts, tests) carries nothing a browser sends on its own, and a request with
    no credentials has nothing to forge. Runs after get_current_user, so a bad token is 401.
    """
    if request.method in SAFE_METHODS or "authorization" in request.headers:
        return
    if ACCESS_COOKIE not in request.cookies:
        return
    verify_origin(request)
    cookie = request.cookies.get(CSRF_COOKIE_NAME, "")
    header = request.headers.get(CSRF_HEADER, "")
    same = bool(cookie) and hmac.compare_digest(cookie.encode(), header.encode())
    if not same or not csrf_token_is_valid(header, user.id, settings):
        raise CsrfError("The security token is missing or wrong. Reload the page and try again.")


def require_role(*roles: Role) -> Callable[..., CurrentUser]:
    """Allow only these roles."""

    def check(user: CurrentUser = Depends(get_current_user)) -> CurrentUser:
        if user.role not in roles:
            raise ForbiddenError()
        return user

    return check
