"""Closes duty sessions that were left open (specification §9.1, third privacy layer)."""

from collections.abc import Callable
from datetime import UTC, datetime, time, timedelta

from app.repositories.base import DutyAutoCloseRepository, DutyClosure
from app.services.job_service import BUSINESS_TZ


def utc_now() -> datetime:
    """The current time, timezone-aware, in UTC."""
    return datetime.now(UTC)


def auto_close_deadline(started_at: datetime, max_hours: int) -> datetime:
    """When a session that started at `started_at` (UTC) must be closed.

    The first of: `max_hours` after it started, or the next midnight in the business
    timezone. A session started at 23:50 therefore ends at 00:00.
    """
    local_start = started_at.astimezone(BUSINESS_TZ)
    next_midnight = datetime.combine(
        local_start.date() + timedelta(days=1), time.min, tzinfo=BUSINESS_TZ
    )
    return min(started_at + timedelta(hours=max_hours), next_midnight.astimezone(UTC))


class DutyAutoCloseService:
    """Ends duty sessions that outlived their deadline. Sessions are never deleted."""

    def __init__(
        self,
        sessions: DutyAutoCloseRepository,
        max_hours: int,
        now: Callable[[], datetime] = utc_now,
    ) -> None:
        self.sessions = sessions
        self.max_hours = max_hours
        self.now = now

    async def close_stale_sessions(self) -> int:
        """Close every open session past its deadline; return how many were closed.

        `ended_at` is the deadline, not the time this ran, so a late run does not
        lengthen anyone's recorded duty time.
        """
        now = self.now()
        closures = []
        for session in await self.sessions.list_open_sessions():
            deadline = auto_close_deadline(session.started_at.replace(tzinfo=UTC), self.max_hours)
            if deadline <= now:
                closures.append(
                    DutyClosure(session_id=session.id, ended_at=deadline.replace(tzinfo=None))
                )
        return await self.sessions.close_sessions(closures)
