from collections.abc import Iterator
from datetime import date, time

import pytest
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient

from app.api.deps import get_current_user, get_job_crud_service
from app.domain.enums import JobPriority, JobStatus
from app.main import create_app
from app.repositories.base import (
    JobAssignee,
    JobCustomer,
    JobRecord,
    JobSiteDetail,
    JobSnapshot,
)
from app.services.job_crud_service import JobCrudService
from tests.fakes import PLANNER, WORKER, FakeJobStatusRepository


def sample_job(
    status: JobStatus = JobStatus.CREATED, assigned_to: JobAssignee | None = None
) -> JobRecord:
    return JobRecord(
        id=1,
        title="Pump check",
        description="Inspect the pump.",
        site=JobSiteDetail(
            id=3,
            name="Mill",
            address="1 Main Road",
            latitude=31.47,
            longitude=74.41,
            customer=JobCustomer(id=1, name="Nishat", contact_name="Ahmed", phone="+920000000000"),
        ),
        job_date=date(2026, 12, 16),
        window_start=time(9),
        window_end=time(10),
        priority=JobPriority.HIGH,
        assigned_to=assigned_to,
        status=status,
        failure_reason=None,
        is_overdue=False,
        version=1,
    )


class FakeJobRepository:
    def __init__(self) -> None:
        self.job = sample_job()
        self.update_saved = True
        self.deleted = False

    async def get_job_detail(self, job_id: int) -> JobRecord | None:
        return self.job if job_id == self.job.id else None

    async def create_job(
        self,
        title: str,
        description: str,
        site_id: int,
        job_date: date,
        window_start: time,
        window_end: time,
        priority: JobPriority,
        assigned_to: int | None,
        changed_by: int,
    ) -> JobRecord | None:
        assignee = None if assigned_to is None else JobAssignee(id=assigned_to, full_name="Usman")
        self.job = sample_job(
            JobStatus.ASSIGNED if assigned_to is not None else JobStatus.CREATED, assignee
        ).model_copy(
            update={
                "title": title,
                "description": description,
                "job_date": job_date,
                "window_start": window_start,
                "window_end": window_end,
                "priority": priority,
            }
        )
        return self.job

    async def update_job(
        self,
        job_id: int,
        title: str,
        description: str,
        site_id: int,
        job_date: date,
        window_start: time,
        window_end: time,
        priority: JobPriority,
        assigned_to: int | None,
        new_status: JobStatus,
        expected_status: JobStatus,
        expected_version: int,
        previous_assignee: int | None,
        changed_by: int,
    ) -> bool:
        if not self.update_saved:
            return False
        assignee = None if assigned_to is None else JobAssignee(id=assigned_to, full_name="Usman")
        self.job = self.job.model_copy(
            update={
                "title": title,
                "description": description,
                "job_date": job_date,
                "window_start": window_start,
                "window_end": window_end,
                "priority": priority,
                "assigned_to": assignee,
                "status": new_status,
                "version": expected_version + 1,
            }
        )
        return True

    async def delete_created_job(self, job_id: int) -> bool:
        if self.job.status != JobStatus.CREATED:
            return False
        self.deleted = True
        return True


@pytest.fixture
def api_client() -> Iterator[
    tuple[AsyncClient, FakeJobRepository, FakeJobStatusRepository, FastAPI]
]:
    jobs = FakeJobRepository()
    statuses = FakeJobStatusRepository()
    statuses.snapshot = JobSnapshot(
        id=1,
        status=JobStatus.CREATED,
        version=1,
        assigned_to=None,
        assigned_to_name=None,
        last_changed_by=None,
        last_changed_at=None,
        last_note=None,
    )
    app = create_app()
    app.dependency_overrides[get_current_user] = lambda: PLANNER
    app.dependency_overrides[get_job_crud_service] = lambda: JobCrudService(jobs, statuses)
    client = AsyncClient(transport=ASGITransport(app), base_url="http://test")
    yield client, jobs, statuses, app
    app.dependency_overrides.clear()


def valid_body() -> dict[str, object]:
    return {
        "title": "Pump check",
        "description": "Inspect the pump.",
        "siteId": 3,
        "jobDate": "2026-12-16",
        "windowStart": "09:00",
        "windowEnd": "10:00",
        "priority": "High",
    }


async def test_job_create_rejects_end_time_not_after_start(
    api_client: tuple[AsyncClient, FakeJobRepository, FakeJobStatusRepository, FastAPI],
) -> None:
    client, _, _, _ = api_client
    body = valid_body()
    body["windowEnd"] = "09:00"
    async with client:
        response = await client.post("/api/jobs", json=body)

    assert response.status_code == 400
    assert response.json()["code"] == "VALIDATION_FAILED"


@pytest.mark.parametrize("window_start", ["09:00:01", "09:00+05:00"])
async def test_job_create_rejects_non_local_hhmm_time(
    api_client: tuple[AsyncClient, FakeJobRepository, FakeJobStatusRepository, FastAPI],
    window_start: str,
) -> None:
    client, _, _, _ = api_client
    body = valid_body()
    body["windowStart"] = window_start
    async with client:
        response = await client.post("/api/jobs", json=body)

    assert response.status_code == 400
    assert response.json()["code"] == "VALIDATION_FAILED"


async def test_planner_can_create_a_job(
    api_client: tuple[AsyncClient, FakeJobRepository, FakeJobStatusRepository, FastAPI],
) -> None:
    client, _, _, _ = api_client
    async with client:
        response = await client.post("/api/jobs", json=valid_body())

    assert response.status_code == 201
    assert response.json()["status"] == "Created"
    assert response.json()["windowStart"] == "09:00"
    assert response.json()["site"]["customer"]["contactName"] == "Ahmed"


async def test_stale_job_update_returns_current_state(
    api_client: tuple[AsyncClient, FakeJobRepository, FakeJobStatusRepository, FastAPI],
) -> None:
    client, _, statuses, _ = api_client
    statuses.snapshot = JobSnapshot(
        id=1,
        status=JobStatus.ASSIGNED,
        version=2,
        assigned_to=WORKER.id,
        assigned_to_name=WORKER.full_name,
        last_changed_by="Planner",
        last_changed_at=None,
        last_note="Assigned",
    )
    body = valid_body()
    body["assignedTo"] = WORKER.id
    body["version"] = 1
    async with client:
        response = await client.put("/api/jobs/1", json=body)

    assert response.status_code == 409
    assert response.json()["code"] == "CONCURRENT_MODIFICATION"
    assert response.json()["current"]["version"] == 2
    assert response.json()["current"]["assignedTo"]["id"] == WORKER.id


async def test_created_job_can_be_updated(
    api_client: tuple[AsyncClient, FakeJobRepository, FakeJobStatusRepository, FastAPI],
) -> None:
    client, jobs, _statuses, _ = api_client
    body = valid_body()
    body.update({"title": "Updated pump check", "version": 1})
    async with client:
        response = await client.put("/api/jobs/1", json=body)

    assert response.status_code == 200
    assert response.json()["title"] == "Updated pump check"
    assert response.json()["version"] == 2
    assert jobs.job.title == "Updated pump check"


async def test_non_created_job_cannot_be_updated_or_deleted(
    api_client: tuple[AsyncClient, FakeJobRepository, FakeJobStatusRepository, FastAPI],
) -> None:
    client, _, statuses, _ = api_client
    statuses.snapshot = statuses.snapshot.model_copy(update={"status": JobStatus.STARTED})
    body = valid_body()
    body["version"] = 1
    async with client:
        updated = await client.put("/api/jobs/1", json=body)
        deleted = await client.delete("/api/jobs/1")

    assert updated.status_code == 409
    assert updated.json()["code"] == "INVALID_TRANSITION"
    assert deleted.status_code == 409
    assert deleted.json()["code"] == "INVALID_TRANSITION"


async def test_created_job_can_be_deleted(
    api_client: tuple[AsyncClient, FakeJobRepository, FakeJobStatusRepository, FastAPI],
) -> None:
    client, jobs, _, _ = api_client
    async with client:
        response = await client.delete("/api/jobs/1")

    assert response.status_code == 204
    assert jobs.deleted


async def test_field_staff_can_only_read_their_own_job(
    api_client: tuple[AsyncClient, FakeJobRepository, FakeJobStatusRepository, FastAPI],
) -> None:
    client, jobs, statuses, app = api_client
    jobs.job = sample_job(JobStatus.ASSIGNED, JobAssignee(id=WORKER.id, full_name=WORKER.full_name))
    app.dependency_overrides[get_current_user] = lambda: WORKER
    statuses.snapshot = statuses.snapshot.model_copy(update={"status": JobStatus.ASSIGNED})
    async with client:
        own_job = await client.get("/api/jobs/1")
        jobs.job = jobs.job.model_copy(
            update={"assigned_to": JobAssignee(id=99, full_name="Another worker")}
        )
        other_job = await client.get("/api/jobs/1")

    assert own_job.status_code == 200
    assert other_job.status_code == 403
