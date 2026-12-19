"""Administrator endpoints for managing user accounts."""

from fastapi import APIRouter, Depends, Query, Request, Response

from app.api.deps import get_user_service, require_role, verify_csrf
from app.core.rate_limit import RESET_PASSWORD_LIMIT, limiter
from app.domain.enums import Role
from app.repositories.base import CurrentUser
from app.schemas.user import (
    ResetPasswordIn,
    UserCreateIn,
    UserListOut,
    UserManagementOut,
    UserUpdateIn,
)
from app.services.user_service import UserService

router = APIRouter(prefix="/users", tags=["users"], dependencies=[Depends(verify_csrf)])
admin_only = require_role(Role.ADMIN)
ERRORS: dict[int | str, dict[str, str]] = {
    400: {"description": "A field is missing or invalid"},
    401: {"description": "Not logged in"},
    403: {"description": "Administrator role required"},
    404: {"description": "User not found"},
    429: {"description": "Too many password reset requests"},
}


@router.get("", summary="List users", responses=ERRORS)
async def list_users(
    role: Role | None = None,
    is_active: bool | None = Query(None, alias="isActive"),
    search: str | None = Query(None, max_length=200),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, alias="pageSize", ge=1, le=100),
    _: CurrentUser = Depends(admin_only),
    service: UserService = Depends(get_user_service),
) -> UserListOut:
    """Return a stable page of users matching optional filters."""
    users, total_count = await service.list_users(role, is_active, search, page, page_size)
    return UserListOut(
        items=[UserManagementOut.model_validate(user) for user in users],
        page=page,
        page_size=page_size,
        total_count=total_count,
    )


@router.get("/{user_id}", summary="Get a user", responses=ERRORS)
async def get_user(
    user_id: int,
    _: CurrentUser = Depends(admin_only),
    service: UserService = Depends(get_user_service),
) -> UserManagementOut:
    """Return one user by ID."""
    return UserManagementOut.model_validate(await service.get_user(user_id))


@router.post("", summary="Create a user", status_code=201, responses=ERRORS)
async def create_user(
    body: UserCreateIn,
    _: CurrentUser = Depends(admin_only),
    service: UserService = Depends(get_user_service),
) -> UserManagementOut:
    """Create a user after hashing their password."""
    user = await service.create_user(body.full_name, body.email, body.password, body.role)
    return UserManagementOut.model_validate(user)


@router.put("/{user_id}", summary="Update a user", responses=ERRORS)
async def update_user(
    user_id: int,
    body: UserUpdateIn,
    _: CurrentUser = Depends(admin_only),
    service: UserService = Depends(get_user_service),
) -> UserManagementOut:
    """Update profile, role and active status."""
    user = await service.update_user(user_id, body.full_name, body.email, body.role, body.is_active)
    return UserManagementOut.model_validate(user)


@router.post(
    "/{user_id}/reset-password",
    summary="Reset a user's password",
    status_code=204,
    responses=ERRORS,
)
@limiter.limit(RESET_PASSWORD_LIMIT)
async def reset_password(
    request: Request,
    user_id: int,
    body: ResetPasswordIn,
    _: CurrentUser = Depends(admin_only),
    service: UserService = Depends(get_user_service),
) -> Response:
    """Replace the user's password and revoke their existing tokens."""
    await service.reset_password(user_id, body.new_password)
    return Response(status_code=204)
