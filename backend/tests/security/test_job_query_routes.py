from datetime import date, time

from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient

from app.api.deps import get_current_user, get_job_query_service
from app.domain.enums import JobPriority, JobStatus
from app.main import create_app
from app.repositories.base import (
    AssignableStaff,
    CurrentUser,
    JobAssignee,
    JobCustomer,
    JobRecord,
    JobSiteDetail,
)
from app.services.job_query_service import JobQueryService
from tests.fakes import OTHER_WORKER, PLANNER, WORKER


def sample_job(
    job_id: int,
    assigned_to: CurrentUser | None,
    job_date: date = date(2026, 12, 16),
    window_start: time = time(9),
    priority: JobPriority = JobPriority.HIGH,
) -> JobRecord:
    assignee = (
        None
        if assigned_to is None
        else JobAssignee(id=assigned_to.id, full_name=assigned_to.full_name)
    )
    return JobRecord(
        id=job_id,
        title=f"Pump check {job_id}",
        description="Inspect the pump.",
        site=JobSiteDetail(
            id=3,
            name="Mill",
            address="1 Main Road",
            latitude=31.47,
            longitude=74.41,
            customer=JobCustomer(id=1, name="Nishat", contact_name="Ahmed", phone="+920000000000"),
        ),
        job_date=job_date,
        window_start=window_start,
        window_end=time(10),
        priority=priority,
        assigned_to=assignee,
        status=JobStatus.ASSIGNED if assigned_to is not None else JobStatus.CREATED,
        failure_reason=None,
        is_overdue=False,
        version=1,
    )


class FakeJobQueryRepository:
    def __init__(self) -> None:
        self.jobs = [sample_job(1, WORKER), sample_job(2, None)]
        self.staff = [
            AssignableStaff(id=WORKER.id, full_name=WORKER.full_name),
            AssignableStaff(id=OTHER_WORKER.id, full_name=OTHER_WORKER.full_name),
        ]
        self.list_request: tuple[object, ...] | None = None
        self.overdue_request = False
        self.my_request: tuple[int, date] | None = None
        self.schedule_range: tuple[date, date] | None = None

    async def list_my_jobs(self, user_id: int, job_date: date) -> list[JobRecord]:
        self.my_request = (user_id, job_date)
        priority_order = {
            JobPriority.URGENT: 0,
            JobPriority.HIGH: 1,
            JobPriority.NORMAL: 2,
            JobPriority.LOW: 3,
        }
        return sorted(
            [
                job
                for job in self.jobs
                if job.job_date == job_date
                and job.assigned_to is not None
                and job.assigned_to.id == user_id
            ],
            key=lambda job: (job.window_start, priority_order[job.priority], job.id),
        )

    async def list_jobs(
        self,
        from_date: date | None,
        to_date: date | None,
        status: JobStatus | None,
        assigned_to: int | None,
        unassigned: bool,
        limit: int,
        offset: int,
        overdue: bool = False,
    ) -> tuple[list[JobRecord], int]:
        self.overdue_request = overdue
        self.list_request = (
            from_date,
            to_date,
            status,
            assigned_to,
            unassigned,
            limit,
            offset,
        )
        return self.jobs[offset : offset + limit], len(self.jobs)

    async def get_schedule(
        self, from_date: date, to_date: date
    ) -> tuple[list[JobRecord], list[AssignableStaff]]:
        self.schedule_range = (from_date, to_date)
        return self.jobs, self.staff


def make_client() -> tuple[AsyncClient, FakeJobQueryRepository, FastAPI]:
    jobs = FakeJobQueryRepository()
    app = create_app()
    app.dependency_overrides[get_current_user] = lambda: PLANNER
    app.dependency_overrides[get_job_query_service] = lambda: JobQueryService(jobs)
    client = AsyncClient(transport=ASGITransport(app), base_url="http://test")
    return client, jobs, app


async def test_planner_job_list_passes_filters_and_returns_page() -> None:
    client, jobs, app = make_client()
    async with client:
        response = await client.get(
            "/api/jobs?from=2026-12-15&to=2026-12-17&status=Assigned&assignedTo=7&page=2&pageSize=1"
        )
    app.dependency_overrides.clear()

    assert response.status_code == 200
    assert jobs.list_request == (
        date(2026, 12, 15),
        date(2026, 12, 17),
        JobStatus.ASSIGNED,
        WORKER.id,
        False,
        1,
        1,
    )
    assert response.json()["page"] == 2
    assert response.json()["pageSize"] == 1
    assert response.json()["totalCount"] == 2
    assert response.json()["items"][0]["site"]["customer"]["contactName"] == "Ahmed"


async def test_job_list_overdue_filter_reaches_the_repository() -> None:
    client, jobs, app = make_client()
    async with client:
        plain = await client.get("/api/jobs")
        assert jobs.overdue_request is False
        overdue = await client.get("/api/jobs?overdue=true")
        invalid = await client.get("/api/jobs?overdue=sometimes")
    app.dependency_overrides.clear()

    assert plain.status_code == 200
    assert overdue.status_code == 200
    assert jobs.overdue_request is True
    assert invalid.status_code == 400


async def test_job_list_rejects_reversed_date_range() -> None:
    client, _, app = make_client()
    async with client:
        response = await client.get("/api/jobs?from=2026-12-17&to=2026-12-15")
    app.dependency_overrides.clear()

    assert response.status_code == 400
    assert response.json()["code"] == "VALIDATION_FAILED"


async def test_job_list_rejects_conflicting_assignee_filters() -> None:
    client, _, app = make_client()
    async with client:
        response = await client.get("/api/jobs?assignedTo=7&unassigned=true")
    app.dependency_overrides.clear()

    assert response.status_code == 400
    assert response.json()["code"] == "VALIDATION_FAILED"


async def test_job_list_accepts_unassigned_filter() -> None:
    client, jobs, app = make_client()
    async with client:
        response = await client.get("/api/jobs?unassigned=true")
    app.dependency_overrides.clear()

    assert response.status_code == 200
    assert jobs.list_request is not None
    assert jobs.list_request[4] is True


async def test_schedule_groups_jobs_and_keeps_empty_active_staff_lane() -> None:
    client, jobs, app = make_client()
    async with client:
        response = await client.get("/api/jobs/schedule?from=2026-12-15&to=2026-12-17")
    app.dependency_overrides.clear()

    assert response.status_code == 200
    assert jobs.schedule_range == (date(2026, 12, 15), date(2026, 12, 17))
    payload = response.json()
    assert [job["id"] for job in payload["unassigned"]] == [2]
    assert [entry["user"]["id"] for entry in payload["staff"]] == [
        OTHER_WORKER.id,
        WORKER.id,
    ]
    assert payload["staff"][0]["jobs"] == []
    assert [job["id"] for job in payload["staff"][1]["jobs"]] == [1]


async def test_field_staff_cannot_use_planner_job_queries() -> None:
    client, _, app = make_client()
    app.dependency_overrides[get_current_user] = lambda: WORKER
    async with client:
        jobs_response = await client.get("/api/jobs")
        schedule_response = await client.get("/api/jobs/schedule?from=2026-12-15&to=2026-12-17")
    app.dependency_overrides.clear()

    assert jobs_response.status_code == 403
    assert schedule_response.status_code == 403


async def test_field_staff_gets_only_own_jobs_in_window_and_priority_order() -> None:
    client, jobs, app = make_client()
    jobs.jobs = [
        sample_job(1, WORKER, window_start=time(10)),
        sample_job(2, OTHER_WORKER, window_start=time(9), priority=JobPriority.URGENT),
        sample_job(3, WORKER, window_start=time(9), priority=JobPriority.HIGH),
        sample_job(4, WORKER, window_start=time(9), priority=JobPriority.URGENT),
        sample_job(5, WORKER, job_date=date(2026, 12, 17), window_start=time(8)),
        sample_job(6, None, window_start=time(8)),
    ]
    app.dependency_overrides[get_current_user] = lambda: WORKER
    async with client:
        response = await client.get("/api/jobs/mine?date=2026-12-16")
    app.dependency_overrides.clear()

    assert response.status_code == 200
    assert jobs.my_request == (WORKER.id, date(2026, 12, 16))
    assert [job["id"] for job in response.json()] == [4, 3, 1]


async def test_planner_cannot_read_field_staff_jobs() -> None:
    client, _, app = make_client()
    async with client:
        response = await client.get("/api/jobs/mine?date=2026-12-16")
    app.dependency_overrides.clear()

    assert response.status_code == 403


async def test_my_jobs_requires_a_date() -> None:
    client, _, app = make_client()
    app.dependency_overrides[get_current_user] = lambda: WORKER
    async with client:
        response = await client.get("/api/jobs/mine")
    app.dependency_overrides.clear()

    assert response.status_code == 400
    assert response.json()["code"] == "VALIDATION_FAILED"
