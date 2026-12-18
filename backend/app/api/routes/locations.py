"""Location endpoints: field staff share their position while on duty; planners read it."""

from fastapi import APIRouter, Depends

from app.api.deps import get_location_service, require_role, verify_csrf
from app.domain.enums import Role
from app.repositories.base import CurrentUser
from app.schemas.location import (
    CurrentPositionOut,
    LocationAcceptedOut,
    LocationIn,
    current_position_out,
)
from app.services.location_service import LocationService

router = APIRouter(prefix="/locations", tags=["locations"], dependencies=[Depends(verify_csrf)])
field_staff = require_role(Role.FIELD_STAFF)
planners = require_role(Role.ADMIN, Role.PLANNER)


@router.post(
    "",
    summary="Share my location",
    status_code=202,
    responses={
        401: {"description": "Not logged in"},
        403: {"description": "Not field staff, or code NOT_ON_DUTY when not on duty"},
    },
)
async def post_location(
    body: LocationIn,
    user: CurrentUser = Depends(field_staff),
    service: LocationService = Depends(get_location_service),
) -> LocationAcceptedOut:
    """Store one position reading. Only allowed while I have an open duty session."""
    await service.record_location(
        user, body.latitude, body.longitude, body.accuracy, body.recorded_at_utc()
    )
    return LocationAcceptedOut()


@router.get(
    "/current",
    summary="Get current positions",
    response_model_exclude_none=True,
    responses={
        401: {"description": "Not logged in"},
        403: {"description": "Only admins and planners can see positions"},
    },
)
async def get_current_positions(
    _user: CurrentUser = Depends(planners),
    service: LocationService = Depends(get_location_service),
) -> list[CurrentPositionOut]:
    """Return the latest position of every on-duty field worker."""
    return [current_position_out(p) for p in await service.current_positions()]
