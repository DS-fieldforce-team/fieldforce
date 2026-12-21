from datetime import date

from fastapi import APIRouter, Depends, Query, Response

from app.api.deps import (
    get_job_crud_service,
    get_job_query_service,
    get_job_service,
    require_role,
    verify_csrf,
)
from app.domain.enums import JobStatus, Role
from app.repositories.base import CurrentUser
from app.schemas.job import (
    AssignJobIn,
    FailJobIn,
    JobHistoryOut,
    JobStatusOut,
    StatusActionIn,
    UnassignJobIn,
)
from app.schemas.job_crud import JobIn, JobOut, JobUpdateIn, job_out
from app.schemas.job_queries import JobListOut, JobScheduleOut, job_list_out, job_schedule_out
from app.services.job_crud_service import JobCrudService
from app.services.job_query_service import JobQueryService
from app.services.job_service import JobService

router = APIRouter(prefix="/jobs", tags=["jobs"], dependencies=[Depends(verify_csrf)])

planner = require_role(Role.ADMIN, Role.PLANNER)
field_staff = require_role(Role.FIELD_STAFF)
job_reader = require_role(Role.ADMIN, Role.PLANNER, Role.FIELD_STAFF)
ERRORS: dict[int | str, dict[str, str]] = {
    400: {"description": "A field is missing or invalid, or the report is missing"},
    401: {"description": "Not logged in"},
    403: {"description": "Wrong role, not your job, or not on duty"},
    404: {"description": "Job not found"},
    409: {
        "description": "Invalid status transition, job not for today, or concurrent modification"
    },
}
IDEMPOTENCY_ERRORS = {
    **ERRORS,
    422: {"description": "This clientRequestId was already used for a different request"},
}


def _request_id(body: StatusActionIn | None) -> str | None:
    """The clientRequestId as the canonical lower-case string, if the caller sent one."""
    return None if body is None or body.client_request_id is None else str(body.client_request_id)


@router.get("", summary="List jobs", responses=ERRORS)
async def list_jobs(
    from_date: date | None = Query(None, alias="from"),
    to_date: date | None = Query(None, alias="to"),
    status: JobStatus | None = None,
    assigned_to: int | None = Query(None, alias="assignedTo", ge=1),
    unassigned: bool = False,
    overdue: bool = Query(
        False, description="Only open jobs whose window has passed (the dashboard's Overdue rule)."
    ),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, alias="pageSize", ge=1, le=100),
    _: CurrentUser = Depends(planner),
    service: JobQueryService = Depends(get_job_query_service),
) -> JobListOut:
    """Return one planner-filtered, paginated page of jobs."""
    jobs, total_count = await service.list_jobs(
        from_date,
        to_date,
        status,
        assigned_to,
        unassigned,
        page,
        page_size,
        overdue,
    )
    return job_list_out(jobs, page, page_size, total_count)


@router.get("/schedule", summary="Get planner schedule", responses=ERRORS)
async def get_schedule(
    from_date: date = Query(alias="from"),
    to_date: date = Query(alias="to"),
    _: CurrentUser = Depends(planner),
    service: JobQueryService = Depends(get_job_query_service),
) -> JobScheduleOut:
    """Return jobs grouped by assignee for an inclusive date range."""
    jobs, staff = await service.get_schedule(from_date, to_date)
    return job_schedule_out(jobs, staff)


@router.get("/mine", summary="List my jobs", responses=ERRORS)
async def list_my_jobs(
    job_date: date = Query(alias="date"),
    user: CurrentUser = Depends(field_staff),
    service: JobQueryService = Depends(get_job_query_service),
) -> list[JobOut]:
    """Return only the caller's jobs for the requested date."""
    jobs = await service.list_my_jobs(user.id, job_date)
    return [job_out(job) for job in jobs]


@router.post("", summary="Create a job", status_code=201, responses=ERRORS)
async def create_job(
    body: JobIn,
    user: CurrentUser = Depends(planner),
    service: JobCrudService = Depends(get_job_crud_service),
) -> JobOut:
    """Create a job, optionally assigned to an active field worker."""
    job = await service.create_job(
        body.title,
        body.description,
        body.site_id,
        body.job_date,
        body.window_start,
        body.window_end,
        body.priority,
        body.assigned_to,
        user,
    )
    return job_out(job)


@router.put("/{job_id}", summary="Update a job", responses=ERRORS)
async def update_job(
    job_id: int,
    body: JobUpdateIn,
    user: CurrentUser = Depends(planner),
    service: JobCrudService = Depends(get_job_crud_service),
) -> JobOut:
    """Update a Created or Assigned job with optimistic concurrency."""
    job = await service.update_job(
        job_id,
        body.title,
        body.description,
        body.site_id,
        body.job_date,
        body.window_start,
        body.window_end,
        body.priority,
        body.assigned_to,
        body.version,
        user,
    )
    return job_out(job)


@router.delete("/{job_id}", summary="Delete a created job", status_code=204, responses=ERRORS)
async def delete_job(
    job_id: int,
    _: CurrentUser = Depends(planner),
    service: JobCrudService = Depends(get_job_crud_service),
) -> Response:
    """Delete a job only while its status is Created."""
    await service.delete_job(job_id)
    return Response(status_code=204)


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


@router.post("/{job_id}/start", summary="Start a job", responses=IDEMPOTENCY_ERRORS)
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


@router.post("/{job_id}/complete", summary="Complete a job", responses=IDEMPOTENCY_ERRORS)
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


@router.post("/{job_id}/fail", summary="Fail a job", responses=IDEMPOTENCY_ERRORS)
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


@router.get("/{job_id}/history", summary="Get job history", responses=ERRORS)
async def get_job_history(
    job_id: int,
    user: CurrentUser = Depends(job_reader),
    service: JobService = Depends(get_job_service),
) -> list[JobHistoryOut]:
    """Return status history oldest first, including the name of each actor."""
    records = await service.get_history(job_id, user)
    return [JobHistoryOut.from_record(record) for record in records]


@router.get("/{job_id}", summary="Get a job", responses=ERRORS)
async def get_job(
    job_id: int,
    user: CurrentUser = Depends(job_reader),
    service: JobCrudService = Depends(get_job_crud_service),
) -> JobOut:
    """Return a job; FieldStaff can only read their own assignment."""
    return job_out(await service.get_job(job_id, user))
