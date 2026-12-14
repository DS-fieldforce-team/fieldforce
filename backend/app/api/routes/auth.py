from fastapi import APIRouter, Depends

from app.api.deps import get_current_user
from app.repositories.base import CurrentUser
from app.schemas.user import UserOut

router = APIRouter(prefix="/auth", tags=["auth"], dependencies=[Depends(get_current_user)])


@router.get("/me", summary="The logged-in user", responses={401: {}})
async def me(user: CurrentUser = Depends(get_current_user)) -> UserOut:
    """Who is logged in (the app calls this on start)."""
    return UserOut.model_validate(user)
