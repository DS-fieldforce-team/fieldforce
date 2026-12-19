from datetime import date, time
from unittest.mock import AsyncMock

import pytest

from app.domain.enums import JobPriority, JobStatus, Role
from app.domain.exceptions import (
    ConcurrencyError,
    ForbiddenError,
    InvalidTransitionError,
    NotFoundError,
    ValidationFailedError,
)
from app.repositories.base import (
    AssignableStaff,
    CurrentUser,
    JobAssignee,
    JobCustomer,
    JobRecord,
    JobRepository,
    JobSiteDetail,
    JobSnapshot,
    JobStatusRepository,
)
from app.services.job_crud_service import JobCrudService
from tests.fakes import PLANNER, WORKER


def make_job(
    status: JobStatus = JobStatus.CREATED, assigned_to: int | None = None, version: int = 1
) -> JobRecord:
    assignee = None
    if assigned_to is not None:
        assignee = JobAssignee(id=assigned_to, full_name="Usman Worker")
    return JobRecord(
        id=42,
        title="Pump check",
        description="Inspect the pump.",
        site=JobSiteDetail(
            id=3,
            name="Main Plant",
            address="1 Main Road",
            latitude=31.47,
            longitude=74.41,
            customer=JobCustomer(
                id=1, name="Nishat Mills", contact_name="Ahmed Khan", phone="+920000000000"
            ),
        ),
        job_date=date(2026, 12, 19),
        window_start=time(9),
        window_end=time(10),
        priority=JobPriority.HIGH,
        assigned_to=assignee,
        status=status,
        failure_reason=None,
        is_overdue=False,
        version=version,
    )


def make_snapshot(
    status: JobStatus = JobStatus.CREATED,
    version: int = 1,
    assigned_to: int | None = None,
) -> JobSnapshot:
    return JobSnapshot(
        id=42,
        status=status,
        version=version,
        assigned_to=assigned_to,
        assigned_to_name="Usman Worker" if assigned_to is not None else None,
        last_changed_by=None,
        last_changed_at=None,
        last_note=None,
    )


def make_service():
    jobs = AsyncMock(spec=JobRepository)
    statuses = AsyncMock(spec=JobStatusRepository)
    return JobCrudService(jobs, statuses), jobs, statuses


async def create_job(service, site_id: int = 3, assigned_to: int | None = None):
    job = make_job()
    return await service.create_job(
        job.title,
        job.description,
        site_id,
        job.job_date,
        job.window_start,
        job.window_end,
        job.priority,
        assigned_to,
        PLANNER,
    )


async def update_job(
    service,
    job: JobRecord | None = None,
    assigned_to: int | None = None,
    version: int = 1,
):
    job = job or make_job()
    return await service.update_job(
        job.id,
        job.title,
        job.description,
        job.site.id,
        job.job_date,
        job.window_start,
        job.window_end,
        job.priority,
        assigned_to,
        version,
        PLANNER,
    )


async def test_field_staff_can_read_only_their_assigned_job():
    service, jobs, _ = make_service()
    jobs.get_job_detail.return_value = make_job(JobStatus.ASSIGNED, WORKER.id)

    result = await service.get_job(42, WORKER)

    assert result.assigned_to.id == WORKER.id


@pytest.mark.parametrize("assigned_to", [None, 8])
async def test_field_staff_cannot_read_unassigned_or_another_workers_job(assigned_to):
    service, jobs, _ = make_service()
    jobs.get_job_detail.return_value = make_job(JobStatus.CREATED, assigned_to)
    field_staff = CurrentUser(
        id=WORKER.id,
        full_name=WORKER.full_name,
        email=WORKER.email,
        role=Role.FIELD_STAFF,
    )

    with pytest.raises(ForbiddenError):
        await service.get_job(42, field_staff)


async def test_get_job_raises_when_missing():
    service, jobs, _ = make_service()
    jobs.get_job_detail.return_value = None

    with pytest.raises(NotFoundError):
        await service.get_job(404, PLANNER)


async def test_create_validates_assignee_before_writing():
    service, jobs, statuses = make_service()
    statuses.get_assignable_staff.return_value = None

    with pytest.raises(ValidationFailedError):
        await create_job(service, assigned_to=WORKER.id)
    jobs.create_job.assert_not_awaited()


async def test_create_job_reports_missing_site():
    service, jobs, statuses = make_service()
    statuses.get_assignable_staff.return_value = AssignableStaff(
        id=WORKER.id, full_name=WORKER.full_name
    )
    jobs.create_job.return_value = None

    with pytest.raises(NotFoundError, match="Site"):
        await create_job(service, site_id=404, assigned_to=WORKER.id)


async def test_create_job_saves_creator_and_validated_assignee():
    service, jobs, statuses = make_service()
    created = make_job(JobStatus.ASSIGNED, WORKER.id)
    jobs.create_job.return_value = created
    statuses.get_assignable_staff.return_value = AssignableStaff(
        id=WORKER.id, full_name=WORKER.full_name
    )

    result = await create_job(service, assigned_to=WORKER.id)

    assert result == created
    jobs.create_job.assert_awaited_once_with(
        created.title,
        created.description,
        created.site.id,
        created.job_date,
        created.window_start,
        created.window_end,
        created.priority,
        WORKER.id,
        PLANNER.id,
    )


async def test_update_rejects_a_stale_version_before_writing():
    service, jobs, statuses = make_service()
    statuses.get_snapshot.return_value = make_snapshot(version=2)

    with pytest.raises(ConcurrencyError) as error:
        await update_job(service)

    assert error.value.extra["current"]["version"] == 2
    jobs.update_job.assert_not_awaited()


async def test_update_saves_with_the_checked_version_and_returns_updated_job():
    service, jobs, statuses = make_service()
    updated = make_job(JobStatus.ASSIGNED, WORKER.id, version=2)
    statuses.get_snapshot.return_value = make_snapshot()
    statuses.get_assignable_staff.return_value = AssignableStaff(
        id=WORKER.id, full_name=WORKER.full_name
    )
    jobs.update_job.return_value = True
    jobs.get_job_detail.return_value = updated

    result = await update_job(service, updated, WORKER.id)

    assert result == updated
    jobs.update_job.assert_awaited_once_with(
        42,
        updated.title,
        updated.description,
        updated.site.id,
        updated.job_date,
        updated.window_start,
        updated.window_end,
        updated.priority,
        WORKER.id,
        JobStatus.ASSIGNED,
        JobStatus.CREATED,
        1,
        None,
        PLANNER.id,
    )


async def test_update_rejects_jobs_that_have_already_started():
    service, jobs, statuses = make_service()
    statuses.get_snapshot.return_value = make_snapshot(JobStatus.STARTED)

    with pytest.raises(InvalidTransitionError):
        await update_job(service)

    jobs.update_job.assert_not_awaited()


async def test_update_reports_a_race_lost_after_the_initial_version_check():
    service, jobs, statuses = make_service()
    statuses.get_snapshot.side_effect = [
        make_snapshot(version=1),
        make_snapshot(JobStatus.ASSIGNED, version=2, assigned_to=WORKER.id),
    ]
    jobs.update_job.return_value = False

    with pytest.raises(ConcurrencyError) as error:
        await update_job(service)

    assert error.value.extra["current"]["version"] == 2


async def test_delete_is_allowed_only_for_created_jobs():
    service, jobs, statuses = make_service()
    statuses.get_snapshot.return_value = make_snapshot()
    jobs.delete_created_job.return_value = True

    await service.delete_job(42)

    jobs.delete_created_job.assert_awaited_once_with(42)

    statuses.get_snapshot.return_value = make_snapshot(JobStatus.ASSIGNED)
    with pytest.raises(InvalidTransitionError):
        await service.delete_job(42)


async def test_delete_reports_a_concurrent_change_if_the_job_still_exists():
    service, jobs, statuses = make_service()
    statuses.get_snapshot.return_value = make_snapshot()
    jobs.delete_created_job.return_value = False

    with pytest.raises(ConcurrencyError):
        await service.delete_job(42)

    assert statuses.get_snapshot.await_count == 2
