from datetime import UTC, date, datetime, timedelta, timezone

import pytest

from app.domain.exceptions import ValidationFailedError
from app.repositories.base import AttentionJob, DashboardCounts, DashboardPeriod
from app.services.dashboard_service import DashboardService, business_now

KARACHI = timezone(timedelta(hours=5))
# 2026-12-16 09:30 in Karachi is 04:30 UTC the same day.
NOW = datetime(2026, 12, 16, 9, 30, tzinfo=KARACHI)


class RecordingDashboardRepository:
    def __init__(self) -> None:
        self.periods: list[DashboardPeriod] = []
        self.limits: list[int] = []

    async def get_counts(self, period: DashboardPeriod) -> DashboardCounts:
        self.periods.append(period)
        return DashboardCounts(completed_today=1, in_progress=2, overdue=3, unassigned=4)

    async def list_attention(
        self, period: DashboardPeriod, limit: int
    ) -> tuple[list[AttentionJob], int]:
        self.periods.append(period)
        self.limits.append(limit)
        return [], 0


def make_service(now: datetime = NOW) -> tuple[DashboardService, RecordingDashboardRepository]:
    repository = RecordingDashboardRepository()
    return DashboardService(repository, now=lambda: now), repository


async def test_no_date_means_today_in_the_business_timezone() -> None:
    # 22:00 UTC on the 15th is already 03:00 on the 16th in Karachi.
    service, repository = make_service(datetime(2026, 12, 15, 22, 0, tzinfo=UTC))

    await service.get_summary(None)

    assert repository.periods[0].day == date(2026, 12, 16)


async def test_today_is_judged_against_the_real_time_for_overdue() -> None:
    service, repository = make_service()

    await service.get_summary(None)

    assert repository.periods[0].as_of == datetime(2026, 12, 16, 9, 30)


async def test_a_clock_in_another_zone_is_converted_to_business_time() -> None:
    service, repository = make_service(datetime(2026, 12, 16, 4, 30, tzinfo=UTC))

    await service.get_summary(None)

    assert repository.periods[0].as_of == datetime(2026, 12, 16, 9, 30)


async def test_the_business_day_is_converted_to_utc_bounds_for_history() -> None:
    service, repository = make_service()

    await service.get_summary(None)

    period = repository.periods[0]
    assert period.day_start_utc == datetime(2026, 12, 15, 19, 0)
    assert period.day_end_utc == datetime(2026, 12, 16, 19, 0)


async def test_another_date_is_judged_at_the_end_of_that_day() -> None:
    service, repository = make_service()

    await service.get_summary(date(2026, 12, 14))

    period = repository.periods[0]
    assert period.day == date(2026, 12, 14)
    assert period.as_of == datetime(2026, 12, 15, 0, 0)
    assert period.day_start_utc == datetime(2026, 12, 13, 19, 0)


async def test_attention_passes_the_limit_and_period_on() -> None:
    service, repository = make_service()

    jobs, total = await service.get_attention(date(2026, 12, 16), 5)

    assert (jobs, total) == ([], 0)
    assert repository.limits == [5]
    assert repository.periods[0].day == date(2026, 12, 16)


async def test_the_last_representable_date_is_a_validation_error_not_a_crash() -> None:
    service, _ = make_service()

    with pytest.raises(ValidationFailedError):
        await service.get_summary(date.max)


def test_business_now_is_in_karachi_time() -> None:
    assert business_now().utcoffset() == timedelta(hours=5)
