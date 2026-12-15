from fastapi import APIRouter, Depends

from app.api.deps import get_job_service, require_role
from app.domain.enums import Role
from app.repositories.base import CurrentUser
from app.schemas.job import FailJobIn, JobStatusOut
from app.services.job_service import JobService

router = APIRouter(prefix="/jobs", tags=["jobs"])

field_staff = require_role(Role.FIELD_STAFF)
ERRORS: dict[int | str, dict[str, str]] = {
    401: {"description": "Not logged in"},
    403: {"description": "Not a field worker, not your job, or not on duty"},
    404: {"description": "Job not found"},
    409: {"description": "Invalid status transition, or the job is not for today"},
}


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
