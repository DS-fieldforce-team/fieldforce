from collections.abc import Callable, Iterator
from dataclasses import dataclass, field
from datetime import datetime

import pytest
from httpx import ASGITransport, AsyncClient

from app.api.deps import get_current_user, get_location_service
from app.domain.enums import Role
from app.main import app
from app.repositories.base import CurrentPosition, CurrentUser, PositionJob, PositionUser
from app.services.location_service import LocationService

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
