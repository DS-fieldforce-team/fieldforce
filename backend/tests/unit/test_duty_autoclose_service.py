from dataclasses import dataclass, field
from datetime import UTC, datetime

from app.repositories.base import DutyClosure, OpenDutySession
from app.services.duty_autoclose_service import DutyAutoCloseService, auto_close_deadline

# Business time is UTC+5, so local midnight is 19:00 UTC.


def utc(day: int, hour: int, minute: int = 0) -> datetime:
    return datetime(2026, 12, day, hour, minute, tzinfo=UTC)


@dataclass
class FakeDutyAutoCloseRepository:
    open_sessions: list[OpenDutySession] = field(default_factory=list)
    closed: list[DutyClosure] = field(default_factory=list)

    def add(self, session_id: int, started_at: datetime) -> None:
        self.open_sessions.append(
            OpenDutySession(id=session_id, started_at=started_at.replace(tzinfo=None))
        )

    async def list_open_sessions(self) -> list[OpenDutySession]:
        return list(self.open_sessions)

    async def close_sessions(self, closures: list[DutyClosure]) -> int:
        self.closed.extend(closures)
        return len(closures)


def service_at(
    now: datetime, sessions: FakeDutyAutoCloseRepository, max_hours: int = 12
) -> DutyAutoCloseService:
    return DutyAutoCloseService(sessions, max_hours, now=lambda: now)


async def test_a_session_open_for_more_than_twelve_hours_is_closed() -> None:
    sessions = FakeDutyAutoCloseRepository()
    sessions.add(1, utc(18, 0, 30))  # 05:30 local

    count = await service_at(utc(18, 13), sessions).close_stale_sessions()

    assert count == 1
    assert sessions.closed == [DutyClosure(session_id=1, ended_at=datetime(2026, 12, 18, 12, 30))]


async def test_a_session_open_for_less_than_twelve_hours_is_kept() -> None:
    sessions = FakeDutyAutoCloseRepository()
    sessions.add(1, utc(18, 1, 30))  # open 11.5 hours

    count = await service_at(utc(18, 13), sessions).close_stale_sessions()

    assert count == 0
    assert sessions.closed == []


async def test_a_session_is_closed_at_local_midnight_even_if_under_twelve_hours_old() -> None:
    sessions = FakeDutyAutoCloseRepository()
    sessions.add(1, utc(18, 18))  # 23:00 local, midnight is 19:00 UTC

    await service_at(utc(18, 19, 30), sessions).close_stale_sessions()

    assert sessions.closed == [DutyClosure(session_id=1, ended_at=datetime(2026, 12, 18, 19, 0))]


async def test_a_session_is_kept_until_local_midnight() -> None:
    sessions = FakeDutyAutoCloseRepository()
    sessions.add(1, utc(18, 18))

    count = await service_at(utc(18, 18, 59), sessions).close_stale_sessions()

    assert count == 0


async def test_a_late_run_ends_the_session_at_its_deadline_not_at_the_run_time() -> None:
    sessions = FakeDutyAutoCloseRepository()
    sessions.add(1, utc(18, 6))  # deadline 18:00 UTC; the job was down for two days

    await service_at(utc(20, 9), sessions).close_stale_sessions()

    assert sessions.closed[0].ended_at == datetime(2026, 12, 18, 18, 0)


async def test_only_the_stale_sessions_are_closed() -> None:
    sessions = FakeDutyAutoCloseRepository()
    sessions.add(1, utc(18, 0, 30))
    sessions.add(2, utc(18, 6))

    count = await service_at(utc(18, 13), sessions).close_stale_sessions()

    assert count == 1
    assert [closure.session_id for closure in sessions.closed] == [1]


async def test_the_limit_comes_from_the_configured_hours() -> None:
    sessions = FakeDutyAutoCloseRepository()
    sessions.add(1, utc(18, 1))

    count = await service_at(utc(18, 7), sessions, max_hours=4).close_stale_sessions()

    assert count == 1
    assert sessions.closed[0].ended_at == datetime(2026, 12, 18, 5, 0)


def test_the_deadline_is_twelve_hours_after_the_start_when_midnight_is_later() -> None:
    assert auto_close_deadline(utc(18, 2), 12) == utc(18, 14)


def test_the_deadline_is_the_next_local_midnight_when_that_is_sooner() -> None:
    assert auto_close_deadline(utc(18, 10), 12) == utc(18, 19)


def test_a_session_started_exactly_at_midnight_runs_until_the_next_midnight() -> None:
    # 19:00 UTC is 00:00 local, so the next local midnight is 24 hours away: twelve hours wins.
    assert auto_close_deadline(utc(18, 19), 12) == utc(19, 7)
