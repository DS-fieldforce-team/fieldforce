from fastapi import APIRouter, Depends

from app.api.deps import get_job_service, require_role, verify_csrf
from app.domain.enums import Role
from app.repositories.base import CurrentUser
from app.schemas.job import AssignJobIn, FailJobIn, JobStatusOut, UnassignJobIn
from app.services.job_service import JobService

router = APIRouter(prefix="/jobs", tags=["jobs"], dependencies=[Depends(verify_csrf)])

planner = require_role(Role.ADMIN, Role.PLANNER)
field_staff = require_role(Role.FIELD_STAFF)
ERRORS: dict[int | str, dict[str, str]] = {
    400: {"description": "A field is missing or invalid, or the report is missing"},
    401: {"description": "Not logged in"},
    403: {"description": "Wrong role, not your job, or not on duty"},
    404: {"description": "Job not found"},
    409: {
        "description": "Invalid status transition, job not for today, or changed by someone else"
    },
}


@router.post("/{job_id}/assign", summary="Assign or reassign a job", responses=ERRORS)
async def assign_job(
    job_id: int,
    body: AssignJobIn,
    user: CurrentUser = Depends(planner),
    service: JobService = Depends(get_job_service),
) -> JobStatusOut:
    """Created -> Assigned, or Assigned -> Assigned (reassign), to an active field worker."""
    return await service.assign(job_id, body.staff_id, body.version, user)


@router.post("/{job_id}/unassign", summary="Take a job back", responses=ERRORS)
async def unassign_job(
    job_id: int,
    body: UnassignJobIn,
    user: CurrentUser = Depends(planner),
    service: JobService = Depends(get_job_service),
) -> JobStatusOut:
    """Assigned -> Created, with nobody assigned."""
    return await service.unassign(job_id, body.version, user)


@router.post("/{job_id}/start", summary="Start a job", responses=ERRORS)
async def start_job(
    job_id: int,
    user: CurrentUser = Depends(field_staff),
    service: JobService = Depends(get_job_service),
) -> JobStatusOut:
    """Assigned -> Started. You must be on duty, and the job must be for today."""
    return await service.start(job_id, user)


@router.post("/{job_id}/complete", summary="Complete a job", responses=ERRORS)
async def complete_job(
    job_id: int,
    user: CurrentUser = Depends(field_staff),
    service: JobService = Depends(get_job_service),
) -> JobStatusOut:
    """Started -> Completed. The job report must be submitted first."""
    return await service.complete(job_id, user)


@router.post("/{job_id}/fail", summary="Fail a job", responses=ERRORS)
async def fail_job(
    job_id: int,
    body: FailJobIn,
    user: CurrentUser = Depends(field_staff),
    service: JobService = Depends(get_job_service),
) -> JobStatusOut:
    """Started -> Failed, with a reason of at least 5 characters."""
    return await service.fail(job_id, user, body.reason)
