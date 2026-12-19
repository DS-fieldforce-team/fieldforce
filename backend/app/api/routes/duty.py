"""Duty endpoints: field staff go on and off duty."""

from fastapi import APIRouter, Depends

from app.api.deps import get_duty_service, require_role, verify_csrf
from app.domain.enums import Role
from app.repositories.base import CurrentUser
from app.schemas.duty import DutyOut, duty_out
from app.services.duty_service import DutyService

router = APIRouter(prefix="/duty", tags=["duty"], dependencies=[Depends(verify_csrf)])
field_staff = require_role(Role.FIELD_STAFF)
ERRORS: dict[int | str, dict[str, str]] = {
    401: {"description": "Not logged in"},
    403: {"description": "Only field staff can go on or off duty"},
}


@router.post("/start", summary="Go on duty", responses=ERRORS)
async def start_duty(
    user: CurrentUser = Depends(field_staff),
    service: DutyService = Depends(get_duty_service),
) -> DutyOut:
    """Open a duty session, or keep the one already open."""
    return duty_out(await service.start_duty(user))


@router.post("/end", summary="Go off duty", responses=ERRORS)
async def end_duty(
    user: CurrentUser = Depends(field_staff),
    service: DutyService = Depends(get_duty_service),
) -> DutyOut:
    """Close the open duty session, if there is one."""
    return duty_out(await service.end_duty(user))


@router.get("/me", summary="Get my duty status", responses=ERRORS)
async def get_my_duty(
    user: CurrentUser = Depends(field_staff),
    service: DutyService = Depends(get_duty_service),
) -> DutyOut:
    """Return whether I am on duty and since when."""
    return duty_out(await service.get_duty(user))
