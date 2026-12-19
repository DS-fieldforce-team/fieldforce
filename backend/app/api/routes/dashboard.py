"""Dashboard endpoints for administrators and planners."""

from datetime import date

from fastapi import APIRouter, Depends, Query

from app.api.deps import get_dashboard_service, require_role, verify_csrf
from app.domain.enums import Role
from app.repositories.base import CurrentUser
from app.schemas.dashboard import (
    AttentionListOut,
    DashboardSummaryOut,
    attention_out,
    summary_out,
)
from app.services.dashboard_service import DashboardService

router = APIRouter(prefix="/dashboard", tags=["dashboard"], dependencies=[Depends(verify_csrf)])

planner = require_role(Role.ADMIN, Role.PLANNER)
ERRORS: dict[int | str, dict[str, str]] = {
    400: {"description": "The date or limit is invalid"},
    401: {"description": "Not logged in"},
    403: {"description": "Wrong role"},
}
DATE_DESCRIPTION = (
    "The business day (Asia/Karachi) to report on, YYYY-MM-DD. Defaults to today. "
    "For today an overdue job is one whose window end has passed; for any other date, "
    "one whose window ended by the end of that date."
)


@router.get("/summary", summary="Get dashboard counters", responses=ERRORS)
async def get_summary(
    day: date | None = Query(None, alias="date", description=DATE_DESCRIPTION),
    _: CurrentUser = Depends(planner),
    service: DashboardService = Depends(get_dashboard_service),
) -> DashboardSummaryOut:
    """Return completed today, in progress, overdue and unassigned, counted in SQL."""
    return summary_out(await service.get_summary(day))


@router.get("/attention", summary="List jobs that need attention", responses=ERRORS)
async def get_attention(
    day: date | None = Query(None, alias="date", description=DATE_DESCRIPTION),
    limit: int = Query(20, ge=1, le=100),
    _: CurrentUser = Depends(planner),
    service: DashboardService = Depends(get_dashboard_service),
) -> AttentionListOut:
    """Return overdue jobs first, then unassigned ones, at most `limit` of them."""
    jobs, total_count = await service.get_attention(day, limit)
    return attention_out(jobs, total_count)
