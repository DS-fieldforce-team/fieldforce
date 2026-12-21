import logging
from collections.abc import Callable, Iterator
from dataclasses import dataclass, field
from datetime import datetime

import pytest
from httpx import ASGITransport, AsyncClient

from app.api.deps import get_current_user, get_location_service, get_user_repository
from app.core.config import Settings, get_settings
from app.domain.enums import Role
from app.main import app
from app.repositories.base import (
    CurrentPosition,
    CurrentUser,
    PingRecord,
    PositionJob,
    PositionUser,
)
from app.services.location_service import LocationService
from tests.fakes import FakeUserRepository

RECORDED = datetime(2026, 12, 15, 4, 30, 0)
VALID = {
    "latitude": 24.8607,
    "longitude": 67.0011,
    "accuracy": 12.5,
    "recordedAt": "2026-12-15T09:30:00+05:00",
}


@dataclass
class FakeLocationRepository:
    """Stores a ping only for users on duty, like the SQL repository."""

    on_duty: set[int]
    pings: list[tuple[int, float, float, float | None, datetime]] = field(default_factory=list)
    positions: list[CurrentPosition] = field(default_factory=list)
    history: dict[int, list[PingRecord]] = field(default_factory=dict)
    known_users: set[int] = field(default_factory=lambda: {3, 7})

    async def add_ping(
        self,
        user_id: int,
        latitude: float,
        longitude: float,
        accuracy_m: float | None,
        recorded_at: datetime,
    ) -> bool:
        if user_id not in self.on_duty:
            return False
        self.pings.append((user_id, latitude, longitude, accuracy_m, recorded_at))
        return True

    async def list_current_positions(self) -> list[CurrentPosition]:
        return self.positions

    async def list_pings(
        self, user_id: int, from_utc: datetime, to_utc: datetime, limit: int, offset: int
    ) -> tuple[list[PingRecord], int] | None:
        if user_id not in self.known_users:
            return None
        inside = [p for p in self.history.get(user_id, []) if from_utc <= p.recorded_at <= to_utc]
        inside.sort(key=lambda p: p.recorded_at, reverse=True)
        return inside[offset : offset + limit], len(inside)


def user_with(role: Role) -> CurrentUser:
    return CurrentUser(id=7, full_name="Staff Example", email="staff@example.test", role=role)


@pytest.fixture
def as_user() -> Iterator[Callable[..., tuple[AsyncClient, FakeLocationRepository]]]:
    def sign_in(role: Role, on_duty: bool = True) -> tuple[AsyncClient, FakeLocationRepository]:
        repository = FakeLocationRepository(on_duty={7} if on_duty else set())
        app.dependency_overrides.clear()
        app.dependency_overrides[get_current_user] = lambda: user_with(role)
        app.dependency_overrides[get_location_service] = lambda: LocationService(repository)
        return AsyncClient(transport=ASGITransport(app), base_url="http://test"), repository

    yield sign_in
    app.dependency_overrides.clear()


async def test_on_duty_field_staff_post_a_location_and_it_is_stored_as_utc(as_user) -> None:
    client, repository = as_user(Role.FIELD_STAFF)
    async with client:
        response = await client.post("/api/locations", json=VALID)

    assert response.status_code == 202
    assert response.json() == {"accepted": True}
    assert repository.pings == [(7, 24.8607, 67.0011, 12.5, RECORDED)]


async def test_accuracy_is_optional(as_user) -> None:
    client, repository = as_user(Role.FIELD_STAFF)
    body = {key: value for key, value in VALID.items() if key != "accuracy"}
    async with client:
        response = await client.post("/api/locations", json=body)

    assert response.status_code == 202
    assert repository.pings[0][3] is None


async def test_z7_posting_a_location_while_off_duty_is_refused_and_nothing_is_stored(
    as_user,
) -> None:
    client, repository = as_user(Role.FIELD_STAFF, on_duty=False)
    async with client:
        response = await client.post("/api/locations", json=VALID)

    assert response.status_code == 403
    assert response.json()["code"] == "NOT_ON_DUTY"
    assert repository.pings == []


@pytest.mark.parametrize(
    "change",
    [
        {"latitude": 90.5},
        {"latitude": -91},
        {"longitude": 180.1},
        {"longitude": -181},
        {"accuracy": -1},
        {"accuracy": 1_000_000},
        {"latitude": "north"},
        {"recordedAt": "2026-12-15T09:30:00"},  # no time zone
        {"recordedAt": "yesterday"},
        {"userId": 9},  # a field we do not define
    ],
)
async def test_an_invalid_location_is_a_400_and_nothing_is_stored(as_user, change: dict) -> None:
    client, repository = as_user(Role.FIELD_STAFF)
    async with client:
        response = await client.post("/api/locations", json={**VALID, **change})

    assert response.status_code == 400
    assert repository.pings == []


@pytest.mark.parametrize("missing", ["latitude", "longitude", "recordedAt"])
async def test_a_location_missing_a_required_field_is_a_400(as_user, missing: str) -> None:
    client, repository = as_user(Role.FIELD_STAFF)
    async with client:
        response = await client.post(
            "/api/locations", json={k: v for k, v in VALID.items() if k != missing}
        )

    assert response.status_code == 400
    assert repository.pings == []


@pytest.mark.parametrize("role", [Role.ADMIN, Role.PLANNER])
async def test_only_field_staff_can_post_a_location(as_user, role: Role) -> None:
    client, repository = as_user(role)
    repository.on_duty.add(7)
    async with client:
        response = await client.post("/api/locations", json=VALID)

    assert response.status_code == 403
    assert response.json()["code"] == "FORBIDDEN"
    assert repository.pings == []


@pytest.mark.parametrize("role", [Role.ADMIN, Role.PLANNER])
async def test_admin_and_planner_see_current_positions_with_the_started_job(
    as_user, role: Role
) -> None:
    client, repository = as_user(role)
    repository.positions = [
        CurrentPosition(
            user=PositionUser(id=3, full_name="Ayesha Khan"),
            latitude=24.86,
            longitude=67.0,
            recorded_at=RECORDED,
            current_job=PositionJob(id=41, title="Fix the pump"),
        ),
        CurrentPosition(
            user=PositionUser(id=4, full_name="Bilal Ahmed"),
            latitude=24.9,
            longitude=67.1,
            recorded_at=RECORDED,
            current_job=None,
        ),
    ]
    async with client:
        response = await client.get("/api/locations/current")

    assert response.status_code == 200
    assert response.json() == [
        {
            "user": {"id": 3, "fullName": "Ayesha Khan"},
            "latitude": 24.86,
            "longitude": 67.0,
            "recordedAt": "2026-12-15T04:30:00Z",
            "currentJob": {"id": 41, "title": "Fix the pump"},
        },
        {
            "user": {"id": 4, "fullName": "Bilal Ahmed"},
            "latitude": 24.9,
            "longitude": 67.1,
            "recordedAt": "2026-12-15T04:30:00Z",
        },
    ]


async def test_current_positions_is_an_empty_list_when_nobody_is_on_duty(as_user) -> None:
    client, _ = as_user(Role.PLANNER)
    async with client:
        response = await client.get("/api/locations/current")

    assert response.status_code == 200
    assert response.json() == []


async def test_z8_field_staff_cannot_read_current_positions(as_user) -> None:
    client, repository = as_user(Role.FIELD_STAFF)
    repository.positions = [
        CurrentPosition(
            user=PositionUser(id=3, full_name="Ayesha Khan"),
            latitude=24.86,
            longitude=67.0,
            recorded_at=RECORDED,
            current_job=None,
        )
    ]
    async with client:
        response = await client.get("/api/locations/current")

    assert response.status_code == 403
    assert response.json()["code"] == "FORBIDDEN"
    assert "Ayesha" not in response.text


def ping(minute: int, accuracy: float | None = 5.0) -> PingRecord:
    return PingRecord(
        latitude=24.86 + minute / 1000,
        longitude=67.0,
        accuracy_m=accuracy,
        recorded_at=datetime(2026, 12, 15, 4, minute, 0),
    )


HISTORY_QUERY = "/api/locations/history?userId=3&from=2026-12-15T00:00:00Z&to=2026-12-16T00:00:00Z"


async def test_admin_reads_a_workers_ping_history_newest_first_as_utc(as_user) -> None:
    client, repository = as_user(Role.ADMIN)
    repository.history[3] = [ping(10), ping(30, accuracy=None), ping(20)]
    async with client:
        response = await client.get(HISTORY_QUERY)

    assert response.status_code == 200
    assert response.json() == {
        "items": [
            {
                "latitude": 24.89,
                "longitude": 67.0,
                "accuracy": None,
                "recordedAt": "2026-12-15T04:30:00Z",
            },
            {
                "latitude": 24.88,
                "longitude": 67.0,
                "accuracy": 5.0,
                "recordedAt": "2026-12-15T04:20:00Z",
            },
            {
                "latitude": 24.87,
                "longitude": 67.0,
                "accuracy": 5.0,
                "recordedAt": "2026-12-15T04:10:00Z",
            },
        ],
        "page": 1,
        "pageSize": 20,
        "totalCount": 3,
    }


async def test_ping_history_is_paginated_and_the_total_covers_every_page(as_user) -> None:
    client, repository = as_user(Role.ADMIN)
    repository.history[3] = [ping(minute) for minute in range(5)]
    async with client:
        response = await client.get(HISTORY_QUERY + "&page=2&pageSize=2")

    body = response.json()
    assert response.status_code == 200
    assert [item["recordedAt"] for item in body["items"]] == [
        "2026-12-15T04:02:00Z",
        "2026-12-15T04:01:00Z",
    ]
    assert (body["page"], body["pageSize"], body["totalCount"]) == (2, 2, 5)


async def test_ping_history_only_returns_pings_inside_the_range_in_utc(as_user) -> None:
    client, repository = as_user(Role.ADMIN)
    repository.history[3] = [ping(10), ping(30)]
    async with client:
        # 09:15+05:00 is 04:15Z, so only the 04:30 ping is at or after it.
        response = await client.get(
            "/api/locations/history?userId=3&from=2026-12-15T09:15:00%2B05:00"
            "&to=2026-12-15T05:00:00Z"
        )

    assert response.status_code == 200
    assert [item["recordedAt"] for item in response.json()["items"]] == ["2026-12-15T04:30:00Z"]


async def test_a_worker_with_no_pings_in_the_range_gets_an_empty_page(as_user) -> None:
    client, _ = as_user(Role.ADMIN)
    async with client:
        response = await client.get(HISTORY_QUERY)

    assert response.status_code == 200
    assert response.json()["items"] == []
    assert response.json()["totalCount"] == 0


async def test_ping_history_of_an_unknown_user_is_404(as_user) -> None:
    client, _ = as_user(Role.ADMIN)
    async with client:
        response = await client.get(HISTORY_QUERY.replace("userId=3", "userId=999"))

    assert response.status_code == 404
    assert response.json()["code"] == "NOT_FOUND"


@pytest.mark.parametrize(
    "query",
    [
        "from=2026-12-15T00:00:00Z&to=2026-12-16T00:00:00Z",  # no userId
        "userId=3&to=2026-12-16T00:00:00Z",  # no from
        "userId=3&from=2026-12-15T00:00:00Z",  # no to
        "userId=0&from=2026-12-15T00:00:00Z&to=2026-12-16T00:00:00Z",
        "userId=x&from=2026-12-15T00:00:00Z&to=2026-12-16T00:00:00Z",
        "userId=3&from=2026-12-15T00:00:00&to=2026-12-16T00:00:00Z",  # no time zone
        "userId=3&from=yesterday&to=2026-12-16T00:00:00Z",
        "userId=3&from=2026-12-16T00:00:00Z&to=2026-12-15T00:00:00Z",  # to before from
        "userId=3&from=2026-12-01T00:00:00Z&to=2027-01-01T00:00:01Z",  # 31 days and a second
        "userId=3&from=2026-12-15T00:00:00Z&to=2026-12-16T00:00:00Z&page=0",
        "userId=3&from=2026-12-15T00:00:00Z&to=2026-12-16T00:00:00Z&pageSize=0",
        "userId=3&from=2026-12-15T00:00:00Z&to=2026-12-16T00:00:00Z&pageSize=101",
    ],
)
async def test_an_invalid_ping_history_request_is_a_400(as_user, query: str) -> None:
    client, repository = as_user(Role.ADMIN)
    repository.history[3] = [ping(10)]
    async with client:
        response = await client.get(f"/api/locations/history?{query}")

    assert response.status_code == 400
    assert response.json()["code"] == "VALIDATION_FAILED"


async def test_a_range_of_exactly_31_days_is_allowed(as_user) -> None:
    client, _ = as_user(Role.ADMIN)
    async with client:
        response = await client.get(
            "/api/locations/history?userId=3&from=2026-12-01T00:00:00Z&to=2027-01-01T00:00:00Z"
        )

    assert response.status_code == 200


async def test_each_ping_history_read_is_logged_with_both_ids_and_no_coordinates(
    as_user, caplog
) -> None:
    client, repository = as_user(Role.ADMIN)
    repository.history[3] = [ping(10)]
    with caplog.at_level(logging.INFO, logger="app.services.location_service"):
        async with client:
            await client.get(HISTORY_QUERY)

    ours = [r for r in caplog.records if r.name == "app.services.location_service"]
    assert [r.getMessage() for r in ours] == ["Admin 7 read the location history of user 3"]
    assert "24.8" not in caplog.text


@pytest.mark.parametrize("role", [Role.PLANNER, Role.FIELD_STAFF])
async def test_z9_only_an_admin_can_read_ping_history(as_user, role: Role, caplog) -> None:
    client, repository = as_user(role)
    repository.history[3] = [ping(10)]
    with caplog.at_level(logging.INFO):
        async with client:
            response = await client.get(HISTORY_QUERY)

    assert response.status_code == 403
    assert response.json()["code"] == "FORBIDDEN"
    assert "24.87" not in response.text
    assert "read the location history" not in caplog.text


async def test_z10_ping_history_needs_a_signed_in_user() -> None:
    app.dependency_overrides.clear()
    app.dependency_overrides[get_user_repository] = lambda: FakeUserRepository()
    app.dependency_overrides[get_settings] = lambda: Settings(jwt_secret="x" * 40)
    async with AsyncClient(transport=ASGITransport(app), base_url="http://test") as client:
        response = await client.get(HISTORY_QUERY)

    assert response.status_code == 401
    app.dependency_overrides.clear()
