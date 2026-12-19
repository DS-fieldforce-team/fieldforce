"""Location endpoints: field staff share their position while on duty; planners read it."""

from datetime import UTC

from fastapi import APIRouter, Depends, Query
from pydantic import AwareDatetime

from app.api.deps import get_location_service, require_role, verify_csrf
from app.domain.enums import Role
from app.repositories.base import CurrentUser
from app.schemas.location import (
    CurrentPositionOut,
    LocationAcceptedOut,
    LocationIn,
    PingHistoryOut,
    current_position_out,
    ping_history_out,
)
from app.services.location_service import LocationService

router = APIRouter(prefix="/locations", tags=["locations"], dependencies=[Depends(verify_csrf)])
field_staff = require_role(Role.FIELD_STAFF)
planners = require_role(Role.ADMIN, Role.PLANNER)
admin_only = require_role(Role.ADMIN)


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


@router.get(
    "/history",
    summary="Get a worker's ping history",
    responses={
        400: {"description": "A parameter is missing or invalid, or the range is wrong"},
        401: {"description": "Not logged in"},
        403: {"description": "Only admins can read ping history"},
        404: {"description": "User not found"},
    },
)
async def get_ping_history(
    user_id: int = Query(alias="userId", ge=1),
    from_time: AwareDatetime = Query(alias="from", description="Start, with a zone, e.g. ...Z"),
    to_time: AwareDatetime = Query(alias="to", description="End (inclusive), at most 31 days on"),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, alias="pageSize", ge=1, le=100),
    admin: CurrentUser = Depends(admin_only),
    service: LocationService = Depends(get_location_service),
) -> PingHistoryOut:
    """Return one worker's stored pings in a time range, newest first. Each read is logged."""
    pings, total_count = await service.ping_history(
        admin,
        user_id,
        from_time.astimezone(UTC).replace(tzinfo=None),
        to_time.astimezone(UTC).replace(tzinfo=None),
        page,
        page_size,
    )
    return ping_history_out(pings, page, page_size, total_count)
