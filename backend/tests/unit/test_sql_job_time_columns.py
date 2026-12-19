"""asyncmy returns MySQL TIME columns as timedelta; job reads must still build JobRecords."""

from datetime import date, time, timedelta

from app.domain.enums import JobPriority
from app.repositories.db_values import time_from_db
from app.repositories.sql_jobs import SqlJobRepository

JOB_DAY = date(2026, 12, 21)


def job_row(**overrides):
    """One joined job row as the real driver returns it: TIME columns are timedeltas."""
    row = {
        "id": 1,
        "title": "Replace meter",
        "description": "Swap the old meter",
        "job_date": JOB_DAY,
        "window_start": timedelta(hours=8),
        "window_end": timedelta(hours=9, minutes=30, seconds=15),
        "priority": "Normal",
        "status": "Created",
        "failure_reason": None,
        "version": 1,
        "assigned_to": None,
        "site_id": 5,
        "site_name": "Head office",
        "site_address": "1 Main Road",
        "site_latitude": 24.86,
        "site_longitude": 67.0,
        "customer_id": 3,
        "customer_name": "Acme",
        "customer_contact_name": "Ayesha",
        "customer_phone": "0300",
        "assigned_to_id": None,
        "assigned_to_name": None,
        "is_overdue": 0,
    }
    return {**row, **overrides}


class Mappings(list):
    def first(self):
        return self[0] if self else None


class Result:
    def __init__(self, rows, lastrowid=None) -> None:
        self.rows = rows
        self.lastrowid = lastrowid

    def mappings(self) -> Mappings:
        return Mappings(self.rows)

    def scalar_one(self) -> int:
        return len(self.rows)

    def first(self):
        return self.rows[0] if self.rows else None


class JobRowsConnection:
    """Stands in for AsyncConnection: every job SELECT answers one timedelta-style row."""

    def __init__(self) -> None:
        self.rows = [job_row()]

    async def execute(self, statement, params=None):
        sql = " ".join(str(statement).split())
        if sql.startswith("SELECT COUNT(*)"):
            return Result(self.rows)
        if sql.startswith("SELECT id, full_name FROM users"):
            return Result([{"id": 9, "full_name": "Usman Worker"}])
        if sql.startswith("SELECT id FROM sites"):
            return Result([{"id": 5}])
        if sql.startswith("INSERT INTO jobs"):
            return Result([], lastrowid=1)
        if sql.startswith("SELECT j.id"):
            return Result(self.rows)
        return Result([])

    async def commit(self) -> None:
        return None

    async def rollback(self) -> None:
        return None


def assert_window_is_times(job) -> None:
    assert job.window_start == time(8, 0)
    assert job.window_end == time(9, 30, 15)


def repository() -> SqlJobRepository:
    return SqlJobRepository(JobRowsConnection())  # type: ignore[arg-type]


async def test_list_jobs_reads_time_columns_as_times() -> None:
    jobs, total = await repository().list_jobs(None, None, None, None, False, 20, 0)

    assert total == 1
    assert_window_is_times(jobs[0])


async def test_list_my_jobs_reads_time_columns_as_times() -> None:
    jobs = await repository().list_my_jobs(9, JOB_DAY)

    assert_window_is_times(jobs[0])


async def test_get_schedule_reads_time_columns_as_times() -> None:
    jobs, staff = await repository().get_schedule(JOB_DAY, JOB_DAY)

    assert_window_is_times(jobs[0])
    assert [member.full_name for member in staff] == ["Usman Worker"]


async def test_get_job_detail_reads_time_columns_as_times() -> None:
    job = await repository().get_job_detail(1)

    assert job is not None
    assert_window_is_times(job)


async def test_create_job_returns_the_reloaded_job_with_times() -> None:
    job = await repository().create_job(
        "Replace meter",
        "Swap the old meter",
        5,
        JOB_DAY,
        time(8, 0),
        time(9, 30, 15),
        JobPriority.NORMAL,
        None,
        7,
    )

    assert job is not None
    assert_window_is_times(job)


def test_time_from_db_converts_a_timedelta_and_keeps_a_time() -> None:
    assert time_from_db(timedelta(hours=23, minutes=59, seconds=59)) == time(23, 59, 59)
    assert time_from_db(timedelta(0)) == time(0, 0)
    assert time_from_db(time(8, 30)) == time(8, 30)
