"""Development-only login for the Swagger Authorize button (technical-design section 6, rule 10).

This router is added to the app only when APP_ENV=development. In production the route does not
exist at all, so there is no second login path without rate limiting or cookies.
"""

from typing import Annotated

from fastapi import APIRouter, Depends, Form

from app.api.deps import get_auth_service
from app.schemas.auth import DevTokenOut
from app.services.auth_service import AuthService

router = APIRouter(prefix="/auth", tags=["auth (development only)"])


@router.post(
    "/token",
    summary="Get a Bearer token for Swagger (development only)",
    responses={401: {"description": "Wrong email or password"}},
)
async def token(
    username: Annotated[str, Form(min_length=1, max_length=254, description="The email")],
    password: Annotated[str, Form(min_length=1, max_length=128)],
    service: AuthService = Depends(get_auth_service),
) -> DevTokenOut:
    """Same checks as /auth/login, but the token is in the body and no cookie is set."""
    result = await service.login(username, password)
    return DevTokenOut(access_token=result.token)
