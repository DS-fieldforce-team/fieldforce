"""Response models for planner job queries."""

from pydantic import BaseModel, ConfigDict, Field

from app.repositories.base import AssignableStaff, JobRecord
from app.schemas.job_crud import JobAssigneeOut, JobOut, job_out


class JobListOut(BaseModel):
    """A page of jobs matching planner filters."""

    model_config = ConfigDict(populate_by_name=True)

    items: list[JobOut]
    page: int
    page_size: int = Field(serialization_alias="pageSize")
    total_count: int = Field(serialization_alias="totalCount")


class JobScheduleStaffOut(BaseModel):
    """One staff member and the jobs assigned to them."""

    user: JobAssigneeOut
    jobs: list[JobOut]


class JobScheduleOut(BaseModel):
    """Planner schedule with separate unassigned and staff lanes."""

    unassigned: list[JobOut]
    staff: list[JobScheduleStaffOut]


def job_list_out(jobs: list[JobRecord], page: int, page_size: int, total_count: int) -> JobListOut:
    """Convert repository jobs into a paginated API response."""
    return JobListOut(
        items=[job_out(job) for job in jobs],
        page=page,
        page_size=page_size,
        total_count=total_count,
    )


def job_schedule_out(jobs: list[JobRecord], staff: list[AssignableStaff]) -> JobScheduleOut:
    """Group assigned jobs by staff and retain empty lanes for active field workers."""
    staff_by_id = {user.id: user for user in staff}
    jobs_by_staff: dict[int, list[JobOut]] = {user.id: [] for user in staff}
    unassigned: list[JobOut] = []

    for job in jobs:
        output = job_out(job)
        assignee = job.assigned_to
        if assignee is None:
            unassigned.append(output)
            continue
        staff_by_id.setdefault(
            assignee.id,
            AssignableStaff(id=assignee.id, full_name=assignee.full_name),
        )
        jobs_by_staff.setdefault(assignee.id, []).append(output)

    ordered_staff = sorted(
        staff_by_id.values(), key=lambda user: (user.full_name.casefold(), user.id)
    )
    return JobScheduleOut(
        unassigned=unassigned,
        staff=[
            JobScheduleStaffOut(
                user=JobAssigneeOut.model_validate(user),
                jobs=jobs_by_staff[user.id],
            )
            for user in ordered_staff
        ],
    )
