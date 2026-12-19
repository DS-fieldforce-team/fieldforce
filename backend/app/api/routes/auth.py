from fastapi import APIRouter, Depends, Request, Response

from app.api.deps import get_auth_service, get_current_user, verify_csrf, verify_origin
from app.core.config import Settings, get_settings
from app.core.csrf import CSRF_COOKIE, set_csrf_cookie
from app.core.rate_limit import CHANGE_PASSWORD_LIMIT, LOGIN_LIMIT, LOGIN_SCOPE, limiter
from app.core.security import ACCESS_COOKIE
from app.repositories.base import CurrentUser
from app.schemas.auth import ChangePasswordIn, LoginIn, LoginOut, SessionUser
from app.schemas.user import MeOut
from app.services.auth_service import AuthService

router = APIRouter(prefix="/auth", tags=["auth"])

# The cookie is sent only to /api, only over HTTPS (localhost counts), never to other sites,
# and JavaScript cannot read it.
COOKIE_PATH = "/api"


@router.post(
    "/login",
    summary="Log in",
    dependencies=[Depends(verify_origin)],
    responses={
        400: {"description": "Missing field, or the request came from another website"},
        401: {"description": "Wrong email or password"},
        429: {"description": "More than 5 attempts in a minute from this address"},
    },
)
@limiter.shared_limit(LOGIN_LIMIT, scope=LOGIN_SCOPE)
async def login(
    request: Request,
    body: LoginIn,
    response: Response,
    service: AuthService = Depends(get_auth_service),
    settings: Settings = Depends(get_settings),
) -> LoginOut:
    """Check the password and set the ff_access cookie. The token is not in the response body."""
    result = await service.login(body.email, body.password)
    response.set_cookie(
        ACCESS_COOKIE,
        result.token,
        max_age=settings.jwt_expiry_hours * 3600,
        path=COOKIE_PATH,
        secure=settings.cookie_secure,
        httponly=True,
        samesite="strict",
    )
    set_csrf_cookie(response, result.user.id, settings)
    return LoginOut(user=SessionUser.model_validate(result.user), expires_at=result.expires_at)


@router.post(
    "/logout",
    summary="Log out",
    status_code=204,
    dependencies=[Depends(verify_csrf)],
    responses={400: {"description": "CSRF token missing or wrong"}, 401: {}},
)
async def logout(
    response: Response,
    user: CurrentUser = Depends(get_current_user),
    service: AuthService = Depends(get_auth_service),
    settings: Settings = Depends(get_settings),
) -> None:
    """End every session of this user and clear the cookie."""
    await service.logout(user.id)
    response.delete_cookie(
        ACCESS_COOKIE,
        path=COOKIE_PATH,
        secure=settings.cookie_secure,
        httponly=True,
        samesite="strict",
    )
    response.delete_cookie(CSRF_COOKIE, path="/", secure=settings.cookie_secure, samesite="strict")


@router.get("/me", summary="The logged-in user", responses={401: {}})
async def me(
    response: Response,
    user: CurrentUser = Depends(get_current_user),
    settings: Settings = Depends(get_settings),
) -> MeOut:
    """Who is logged in (the app calls this on start). Also refreshes the XSRF-TOKEN cookie."""
    set_csrf_cookie(response, user.id, settings)
    return MeOut.model_validate(user)


@router.post(
    "/change-password",
    summary="Change your own password",
    dependencies=[Depends(verify_csrf)],
    responses={
        400: {"description": "Wrong current password, weak new password, or CSRF failure"},
        401: {},
        429: {"description": "More than 5 attempts in a minute from this address"},
    },
)
@limiter.limit(CHANGE_PASSWORD_LIMIT)
async def change_password(
    request: Request,
    body: ChangePasswordIn,
    response: Response,
    user: CurrentUser = Depends(get_current_user),
    service: AuthService = Depends(get_auth_service),
    settings: Settings = Depends(get_settings),
) -> LoginOut:
    """Replace your password. Every old session ends; this response sets a fresh cookie."""
    result = await service.change_password(user, body.current_password, body.new_password)
    response.set_cookie(
        ACCESS_COOKIE,
        result.token,
        max_age=settings.jwt_expiry_hours * 3600,
        path=COOKIE_PATH,
        secure=settings.cookie_secure,
        httponly=True,
        samesite="strict",
    )
    set_csrf_cookie(response, result.user.id, settings)
    return LoginOut(user=SessionUser.model_validate(result.user), expires_at=result.expires_at)
