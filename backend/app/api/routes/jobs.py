from fastapi import APIRouter, Depends

from app.api.deps import get_job_service, require_role, verify_csrf
from app.domain.enums import Role
from app.repositories.base import CurrentUser
from app.schemas.job import AssignJobIn, FailJobIn, JobStatusOut, StatusActionIn, UnassignJobIn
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
    422: {"description": "This clientRequestId was already used for a different request"},
}


def _request_id(body: StatusActionIn | None) -> str | None:
    """The clientRequestId as the canonical lower-case string, if the caller sent one."""
    return None if body is None or body.client_request_id is None else str(body.client_request_id)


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
    body: StatusActionIn | None = None,
    user: CurrentUser = Depends(field_staff),
    service: JobService = Depends(get_job_service),
) -> JobStatusOut:
    """Assigned -> Started. You must be on duty, and the job must be for today.

    A repeat with the same clientRequestId returns the first answer and changes nothing.
    """
    return await service.start(job_id, user, _request_id(body))


@router.post("/{job_id}/complete", summary="Complete a job", responses=ERRORS)
async def complete_job(
    job_id: int,
    body: StatusActionIn | None = None,
    user: CurrentUser = Depends(field_staff),
    service: JobService = Depends(get_job_service),
) -> JobStatusOut:
    """Started -> Completed. The job report must be submitted first.

    A repeat with the same clientRequestId returns the first answer and changes nothing.
    """
    return await service.complete(job_id, user, _request_id(body))


@router.post("/{job_id}/fail", summary="Fail a job", responses=ERRORS)
async def fail_job(
    job_id: int,
    body: FailJobIn,
    user: CurrentUser = Depends(field_staff),
    service: JobService = Depends(get_job_service),
) -> JobStatusOut:
    """Started -> Failed, with a reason of at least 5 characters.

    A repeat with the same clientRequestId returns the first answer and changes nothing.
    """
    request_id = None if body.client_request_id is None else str(body.client_request_id)
    return await service.fail(job_id, user, body.reason, request_id)
