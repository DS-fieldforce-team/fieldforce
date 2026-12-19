from collections.abc import Callable, Iterator
from dataclasses import dataclass
from datetime import datetime

import pytest
from httpx import ASGITransport, AsyncClient

from app.api.deps import get_current_user, get_duty_service
from app.domain.enums import Role
from app.main import app
from app.repositories.base import CurrentUser, DutyStatus
from app.services.duty_service import DutyService

FIRST_START = datetime(2026, 12, 15, 4, 0, 0)
LATER_START = datetime(2026, 12, 15, 9, 30, 0)


@dataclass
class FakeDutyRepository:
    """Keeps at most one open session per user, like the SQL repository."""

    started: dict[int, datetime]
    next_start: datetime = FIRST_START

    async def get_duty(self, user_id: int) -> DutyStatus:
        return self._status(user_id)

    async def start_duty(self, user_id: int) -> DutyStatus:
        self.started.setdefault(user_id, self.next_start)
        return self._status(user_id)

    async def end_duty(self, user_id: int) -> DutyStatus:
        self.started.pop(user_id, None)
        return self._status(user_id)

    def _status(self, user_id: int) -> DutyStatus:
        started_at = self.started.get(user_id)
        return DutyStatus(on_duty=started_at is not None, started_at=started_at)


def user_with(role: Role) -> CurrentUser:
    return CurrentUser(id=7, full_name="Staff Example", email="staff@example.test", role=role)


@pytest.fixture
def as_user() -> Iterator[Callable[[Role], tuple[AsyncClient, FakeDutyRepository]]]:
    def sign_in(role: Role) -> tuple[AsyncClient, FakeDutyRepository]:
        repository = FakeDutyRepository(started={})
        app.dependency_overrides.clear()
        app.dependency_overrides[get_current_user] = lambda: user_with(role)
        app.dependency_overrides[get_duty_service] = lambda: DutyService(repository)
        return AsyncClient(transport=ASGITransport(app), base_url="http://test"), repository

    yield sign_in
    app.dependency_overrides.clear()


async def test_field_staff_start_duty_and_the_start_time_is_returned_as_utc(as_user) -> None:
    client, _ = as_user(Role.FIELD_STAFF)
    async with client:
        before = await client.get("/api/duty/me")
        started = await client.post("/api/duty/start")
        after = await client.get("/api/duty/me")

    assert before.json() == {"onDuty": False, "startedAt": None}
    assert started.status_code == 200
    assert started.json() == {"onDuty": True, "startedAt": "2026-12-15T04:00:00Z"}
    assert after.json() == started.json()


async def test_starting_duty_twice_keeps_the_first_session(as_user) -> None:
    client, repository = as_user(Role.FIELD_STAFF)
    async with client:
        first = await client.post("/api/duty/start")
        repository.next_start = LATER_START
        second = await client.post("/api/duty/start")

    assert second.status_code == 200
    assert second.json() == first.json()
    assert len(repository.started) == 1


async def test_ending_duty_goes_off_duty_and_ending_again_is_harmless(as_user) -> None:
    client, _ = as_user(Role.FIELD_STAFF)
    async with client:
        await client.post("/api/duty/start")
        ended = await client.post("/api/duty/end")
        ended_again = await client.post("/api/duty/end")

    off_duty = {"onDuty": False, "startedAt": None}
    assert ended.status_code == 200
    assert ended.json() == off_duty
    assert ended_again.json() == off_duty


@pytest.mark.parametrize("role", [Role.ADMIN, Role.PLANNER])
@pytest.mark.parametrize(
    ("method", "url"),
    [("POST", "/api/duty/start"), ("POST", "/api/duty/end"), ("GET", "/api/duty/me")],
)
async def test_only_field_staff_can_use_duty(as_user, role: Role, method: str, url: str) -> None:
    client, repository = as_user(role)
    async with client:
        response = await client.request(method, url)

    assert response.status_code == 403
    assert response.json()["code"] == "FORBIDDEN"
    assert repository.started == {}
