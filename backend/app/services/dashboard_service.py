"""Dashboard use cases: the four counters and the attention list."""

from collections.abc import Callable
from datetime import UTC, date, datetime, time, timedelta

from app.domain.exceptions import ValidationFailedError
from app.repositories.base import (
    AttentionJob,
    DashboardCounts,
    DashboardPeriod,
    DashboardRepository,
)
from app.services.job_service import BUSINESS_TZ


def business_now() -> datetime:
    """The current moment in the business timezone (Asia/Karachi)."""
    return datetime.now(UTC).astimezone(BUSINESS_TZ)


class DashboardService:
    def __init__(
        self, dashboard: DashboardRepository, now: Callable[[], datetime] = business_now
    ) -> None:
        self.dashboard = dashboard
        self.now = now  # one clock for "today" and "window end passed", so they cannot disagree

    async def get_summary(self, day: date | None) -> DashboardCounts:
        """Return the counters for `day` (default: today in the business timezone)."""
        return await self.dashboard.get_counts(self._period(day))

    async def get_attention(self, day: date | None, limit: int) -> tuple[list[AttentionJob], int]:
        """Return up to `limit` overdue or unassigned jobs, overdue first, and the total."""
        return await self.dashboard.list_attention(self._period(day), limit)

    def _period(self, day: date | None) -> DashboardPeriod:
        now = self.now().astimezone(BUSINESS_TZ)
        today = now.date()
        day = today if day is None else day
        try:
            next_day = day + timedelta(days=1)
        except OverflowError:
            message = "date is too far in the future."
            raise ValidationFailedError(message, errors={"date": [message]}) from None
        start = datetime.combine(day, time.min, tzinfo=BUSINESS_TZ)
        end = datetime.combine(next_day, time.min, tzinfo=BUSINESS_TZ)
        # Today: judge "window end passed" against the real time. Any other day: against the end
        # of that day, so a past day shows what was still open by then.
        as_of = now.replace(tzinfo=None) if day == today else end.replace(tzinfo=None)
        return DashboardPeriod(
            day=day,
            as_of=as_of,
            day_start_utc=_utc_naive(start),
            day_end_utc=_utc_naive(end),
        )


def _utc_naive(moment: datetime) -> datetime:
    """History timestamps are UTC DATETIMEs without a zone, so compare with a naive UTC value."""
    return moment.astimezone(UTC).replace(tzinfo=None)
