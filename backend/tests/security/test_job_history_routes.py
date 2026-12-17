from collections.abc import Iterator
from datetime import date, datetime

import pytest
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient

from app.api.deps import get_current_user, get_job_service
from app.domain.enums import JobStatus
from app.main import create_app
from app.repositories.base import CurrentUser, JobForStatus, JobHistoryRecord
from app.services.job_service import JobService
from tests.fakes import PLANNER, WORKER


class FakeJobHistoryRepository:
    def __init__(self) -> None:
        self.job: JobForStatus | None = JobForStatus(
            id=1,
            status=JobStatus.ASSIGNED,
            assigned_to=WORKER.id,
            job_date=date(2026, 12, 17),
        )
        self.history = [
            JobHistoryRecord(
                old_status=None,
                new_status=JobStatus.CREATED,
                changed_by="Sana Planner",
                changed_at=datetime(2026, 12, 16, 8, 0),
                note="Job created",
            ),
            JobHistoryRecord(
                old_status=JobStatus.CREATED,
                new_status=JobStatus.ASSIGNED,
                changed_by="Sana Planner",
                changed_at=datetime(2026, 12, 16, 8, 5),
                note="Assigned to Usman Worker",
            ),
        ]
        self.history_job_id: int | None = None

    async def get_job(self, job_id: int) -> JobForStatus | None:
        return self.job if self.job is not None and job_id == self.job.id else None

    async def get_history(self, job_id: int) -> list[JobHistoryRecord]:
        self.history_job_id = job_id
        return self.history


@pytest.fixture
def history_client() -> Iterator[tuple[AsyncClient, FakeJobHistoryRepository, FastAPI]]:
    repository = FakeJobHistoryRepository()
    app = create_app()
    app.dependency_overrides[get_current_user] = lambda: PLANNER
    app.dependency_overrides[get_job_service] = lambda: JobService(repository)
    client = AsyncClient(transport=ASGITransport(app), base_url="http://test")
    yield client, repository, app
    app.dependency_overrides.clear()


async def test_planner_gets_job_history_oldest_first_with_actor_names(
    history_client: tuple[AsyncClient, FakeJobHistoryRepository, FastAPI],
) -> None:
    client, repository, _ = history_client
    async with client:
        response = await client.get("/api/jobs/1/history")

    assert response.status_code == 200
    assert repository.history_job_id == 1
    assert response.json() == [
        {
            "oldStatus": None,
            "newStatus": "Created",
            "changedBy": "Sana Planner",
            "changedAt": "2026-12-16T08:00:00Z",
            "note": "Job created",
        },
        {
            "oldStatus": "Created",
            "newStatus": "Assigned",
            "changedBy": "Sana Planner",
            "changedAt": "2026-12-16T08:05:00Z",
            "note": "Assigned to Usman Worker",
        },
    ]


async def test_assigned_field_staff_can_read_own_job_history(
    history_client: tuple[AsyncClient, FakeJobHistoryRepository, FastAPI],
) -> None:
    client, _, app = history_client
    app.dependency_overrides[get_current_user] = lambda: WORKER
    async with client:
        response = await client.get("/api/jobs/1/history")

    assert response.status_code == 200


async def test_field_staff_cannot_read_another_workers_job_history(
    history_client: tuple[AsyncClient, FakeJobHistoryRepository, FastAPI],
) -> None:
    client, _, app = history_client
    user = CurrentUser(
        id=8,
        full_name="Other Worker",
        email="other@fieldforce.test",
        role=WORKER.role,
    )
    app.dependency_overrides[get_current_user] = lambda: user
    async with client:
        response = await client.get("/api/jobs/1/history")

    assert response.status_code == 403
    assert response.json()["code"] == "FORBIDDEN"


async def test_history_for_missing_job_returns_not_found(
    history_client: tuple[AsyncClient, FakeJobHistoryRepository, FastAPI],
) -> None:
    client, _, _ = history_client
    async with client:
        response = await client.get("/api/jobs/404/history")

    assert response.status_code == 404
    assert response.json()["code"] == "NOT_FOUND"


async def test_unassigned_job_history_is_forbidden_to_field_staff(
    history_client: tuple[AsyncClient, FakeJobHistoryRepository, FastAPI],
) -> None:
    client, repository, app = history_client
    assert repository.job is not None
    repository.job = repository.job.model_copy(update={"assigned_to": None})
    app.dependency_overrides[get_current_user] = lambda: WORKER
    async with client:
        response = await client.get("/api/jobs/1/history")

    assert response.status_code == 403
