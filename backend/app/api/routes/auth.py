from fastapi import APIRouter, Depends, Response

from app.api.deps import get_auth_service, get_current_user
from app.core.config import Settings, get_settings
from app.core.security import ACCESS_COOKIE
from app.repositories.base import CurrentUser
from app.schemas.auth import LoginIn, LoginOut, SessionUser
from app.schemas.user import UserOut
from app.services.auth_service import AuthService

router = APIRouter(prefix="/auth", tags=["auth"])

# The cookie is sent only to /api, only over HTTPS (localhost counts), never to other sites,
# and JavaScript cannot read it.
COOKIE_PATH = "/api"


@router.post(
    "/login",
    summary="Log in",
    responses={
        400: {"description": "Missing field"},
        401: {"description": "Wrong email or password"},
    },
)
async def login(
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
    return LoginOut(user=SessionUser.model_validate(result.user), expires_at=result.expires_at)


@router.post("/logout", summary="Log out", status_code=204, responses={401: {}})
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


@router.get("/me", summary="The logged-in user", responses={401: {}})
async def me(user: CurrentUser = Depends(get_current_user)) -> UserOut:
    """Who is logged in (the app calls this on start)."""
    return UserOut.model_validate(user)
