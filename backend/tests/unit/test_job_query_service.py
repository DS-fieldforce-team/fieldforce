from datetime import date
from unittest.mock import AsyncMock

import pytest

from app.domain.exceptions import ValidationFailedError
from app.repositories.base import JobRepository
from app.services.job_query_service import JobQueryService


async def test_list_jobs_passes_filters_and_calculated_offset():
    jobs = AsyncMock(spec=JobRepository)
    jobs.list_jobs.return_value = ([], 18)
    service = JobQueryService(jobs)
    start = date(2026, 12, 18)
    end = date(2026, 12, 19)

    result = await service.list_jobs(start, end, None, 7, False, 3, 5)

    assert result == ([], 18)
    jobs.list_jobs.assert_awaited_once_with(start, end, None, 7, False, 5, 10, False)


async def test_list_jobs_passes_the_overdue_filter_to_the_repository():
    jobs = AsyncMock(spec=JobRepository)
    jobs.list_jobs.return_value = ([], 0)

    await JobQueryService(jobs).list_jobs(None, None, None, None, False, 1, 20, overdue=True)

    jobs.list_jobs.assert_awaited_once_with(None, None, None, None, False, 20, 0, True)


async def test_list_jobs_rejects_conflicting_assignee_filters_before_query():
    jobs = AsyncMock(spec=JobRepository)

    with pytest.raises(ValidationFailedError) as error:
        await JobQueryService(jobs).list_jobs(None, None, None, 7, True, 1, 20)

    assert set(error.value.extra["errors"]) == {"assignedTo", "unassigned"}
    jobs.list_jobs.assert_not_awaited()


async def test_list_jobs_rejects_a_reversed_date_range():
    jobs = AsyncMock(spec=JobRepository)

    with pytest.raises(ValidationFailedError) as error:
        await JobQueryService(jobs).list_jobs(
            date(2026, 12, 20), date(2026, 12, 19), None, None, False, 1, 20
        )

    assert set(error.value.extra["errors"]) == {"from", "to"}
    jobs.list_jobs.assert_not_awaited()


async def test_schedule_rejects_a_reversed_date_range_before_query():
    jobs = AsyncMock(spec=JobRepository)

    with pytest.raises(ValidationFailedError):
        await JobQueryService(jobs).get_schedule(date(2026, 12, 20), date(2026, 12, 19))

    jobs.get_schedule.assert_not_awaited()


async def test_my_jobs_passes_the_caller_and_requested_date():
    jobs = AsyncMock(spec=JobRepository)
    jobs.list_my_jobs.return_value = []
    job_date = date(2026, 12, 19)

    result = await JobQueryService(jobs).list_my_jobs(7, job_date)

    assert result == []
    jobs.list_my_jobs.assert_awaited_once_with(7, job_date)
