from datetime import date, datetime, time, timedelta, timezone

import pytest
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient

from app.api.deps import get_current_user, get_dashboard_service
from app.domain.enums import AttentionReason, JobPriority, JobStatus, Role
from app.main import create_app
from app.repositories.base import (
    AttentionJob,
    CurrentUser,
    DashboardCounts,
    DashboardPeriod,
    JobAssignee,
)
from app.services.dashboard_service import DashboardService
from tests.fakes import OTHER_WORKER, PLANNER, WORKER

ADMIN = CurrentUser(id=1, full_name="Maaz Admin", email="maaz@fieldforce.test", role=Role.ADMIN)
NOW = datetime(2026, 12, 16, 9, 30, tzinfo=timezone(timedelta(hours=5)))


class FakeDashboardRepository:
    def __init__(self) -> None:
        self.periods: list[DashboardPeriod] = []
        self.limits: list[int] = []
        self.jobs = [
            AttentionJob(
                id=4,
                title="Pump check",
                site_name="Mill",
                job_date=date(2026, 12, 16),
                window_start=time(8),
                window_end=time(9),
                status=JobStatus.ASSIGNED,
                priority=JobPriority.HIGH,
                assigned_to=JobAssignee(id=WORKER.id, full_name=WORKER.full_name),
                reason=AttentionReason.OVERDUE,
            ),
            AttentionJob(
                id=9,
                title="Boiler check",
                site_name="Plant",
                job_date=date(2026, 12, 17),
                window_start=time(10),
                window_end=time(11, 30),
                status=JobStatus.CREATED,
                priority=JobPriority.NORMAL,
                assigned_to=None,
                reason=AttentionReason.UNASSIGNED,
            ),
        ]

    async def get_counts(self, period: DashboardPeriod) -> DashboardCounts:
        self.periods.append(period)
        return DashboardCounts(completed_today=3, in_progress=2, overdue=1, unassigned=5)

    async def list_attention(
        self, period: DashboardPeriod, limit: int
    ) -> tuple[list[AttentionJob], int]:
        self.periods.append(period)
        self.limits.append(limit)
        return self.jobs[:limit], 42


def make_client(
    user: CurrentUser = PLANNER,
) -> tuple[AsyncClient, FakeDashboardRepository, FastAPI]:
    repository = FakeDashboardRepository()
    app = create_app()
    app.dependency_overrides[get_current_user] = lambda: user
    app.dependency_overrides[get_dashboard_service] = lambda: DashboardService(
        repository, now=lambda: NOW
    )
    return AsyncClient(transport=ASGITransport(app), base_url="http://test"), repository, app


@pytest.mark.parametrize("user", [PLANNER, ADMIN], ids=["planner", "admin"])
async def test_planner_and_admin_get_the_four_counters_in_camel_case(user: CurrentUser) -> None:
    client, _, app = make_client(user)
    async with client:
        response = await client.get("/api/dashboard/summary")
    app.dependency_overrides.clear()

    assert response.status_code == 200
    assert response.json() == {"completedToday": 3, "inProgress": 2, "overdue": 1, "unassigned": 5}


async def test_summary_defaults_to_today_in_the_business_timezone() -> None:
    client, repository, app = make_client()
    async with client:
        await client.get("/api/dashboard/summary")
    app.dependency_overrides.clear()

    assert repository.periods[0].day == date(2026, 12, 16)
    assert repository.periods[0].as_of == datetime(2026, 12, 16, 9, 30)


async def test_summary_accepts_a_date() -> None:
    client, repository, app = make_client()
    async with client:
        response = await client.get("/api/dashboard/summary?date=2026-12-14")
    app.dependency_overrides.clear()

    assert response.status_code == 200
    assert repository.periods[0].day == date(2026, 12, 14)


@pytest.mark.parametrize("value", ["not-a-date", "2026-13-40", "2026-12-16T10:00", ""])
async def test_an_invalid_date_is_400_on_both_endpoints(value: str) -> None:
    client, repository, app = make_client()
    async with client:
        summary = await client.get(f"/api/dashboard/summary?date={value}")
        attention = await client.get(f"/api/dashboard/attention?date={value}")
    app.dependency_overrides.clear()

    assert summary.status_code == attention.status_code == 400
    assert summary.json()["code"] == "VALIDATION_FAILED"
    assert repository.periods == []


async def test_the_largest_date_is_400_not_a_server_error() -> None:
    client, _, app = make_client()
    async with client:
        response = await client.get("/api/dashboard/summary?date=9999-12-31")
    app.dependency_overrides.clear()

    assert response.status_code == 400
    assert response.json()["code"] == "VALIDATION_FAILED"


async def test_attention_returns_the_fields_the_screen_needs() -> None:
    client, repository, app = make_client()
    async with client:
        response = await client.get("/api/dashboard/attention")
    app.dependency_overrides.clear()

    assert response.status_code == 200
    assert repository.limits == [20]  # the standard default
    assert response.json() == {
        "items": [
            {
                "id": 4,
                "title": "Pump check",
                "siteName": "Mill",
                "jobDate": "2026-12-16",
                "windowStart": "08:00",
                "windowEnd": "09:00",
                "status": "Assigned",
                "priority": "High",
                "assignedTo": {"id": WORKER.id, "fullName": WORKER.full_name},
                "reason": "overdue",
            },
            {
                "id": 9,
                "title": "Boiler check",
                "siteName": "Plant",
                "jobDate": "2026-12-17",
                "windowStart": "10:00",
                "windowEnd": "11:30",
                "status": "Created",
                "priority": "Normal",
                "assignedTo": None,
                "reason": "unassigned",
            },
        ],
        "totalCount": 42,
    }


async def test_attention_limit_is_passed_on() -> None:
    client, repository, app = make_client()
    async with client:
        response = await client.get("/api/dashboard/attention?limit=1&date=2026-12-16")
    app.dependency_overrides.clear()

    assert response.status_code == 200
    assert repository.limits == [1]
    assert len(response.json()["items"]) == 1
    assert response.json()["totalCount"] == 42


@pytest.mark.parametrize("limit", ["0", "101", "-1", "abc"])
async def test_attention_limit_is_bounded_to_1_through_100(limit: str) -> None:
    client, repository, app = make_client()
    async with client:
        response = await client.get(f"/api/dashboard/attention?limit={limit}")
    app.dependency_overrides.clear()

    assert response.status_code == 400
    assert repository.limits == []


async def test_attention_accepts_the_largest_limit() -> None:
    client, repository, app = make_client()
    async with client:
        response = await client.get("/api/dashboard/attention?limit=100")
    app.dependency_overrides.clear()

    assert response.status_code == 200
    assert repository.limits == [100]


@pytest.mark.parametrize("path", ["/api/dashboard/summary", "/api/dashboard/attention"])
@pytest.mark.parametrize("user", [WORKER, OTHER_WORKER], ids=["worker", "other-worker"])
async def test_z2_field_staff_get_403_from_every_dashboard_endpoint(
    path: str, user: CurrentUser
) -> None:
    client, repository, app = make_client(user)
    async with client:
        response = await client.get(path)
    app.dependency_overrides.clear()

    assert response.status_code == 403
    assert repository.periods == []  # the service was never reached


@pytest.mark.parametrize("path", ["/api/dashboard/summary", "/api/dashboard/attention"])
async def test_dashboard_endpoints_only_allow_get(path: str) -> None:
    client, _, app = make_client()
    async with client:
        response = await client.post(path)
    app.dependency_overrides.clear()

    assert response.status_code == 405
