"""Run the real dashboard SQL on SQLite to prove each definition in specification section 8.

SQLite stands in for MySQL here: the two statements use only portable SQL except FIELD(), which
is registered below. Dates and times are stored as ISO text, which sorts the same way.
"""

from collections.abc import Iterator
from datetime import date, datetime, time, timedelta

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.engine import Connection

from app.domain.enums import AttentionReason
from app.repositories.base import DashboardPeriod
from app.repositories.sql_dashboard import SqlDashboardRepository

TODAY = date(2026, 12, 16)


def period(now: datetime, day: date = TODAY) -> DashboardPeriod:
    """The period the service builds for `day`, with the clock fixed at `now` (Karachi time)."""
    start_utc = datetime.combine(day, time.min) - timedelta(hours=5)  # Karachi is UTC+5
    return DashboardPeriod(
        day=day, as_of=now, day_start_utc=start_utc, day_end_utc=start_utc + timedelta(days=1)
    )


class SyncAsAsync:
    """Lets the async repository run on a plain SQLite connection."""

    def __init__(self, connection: Connection) -> None:
        self.connection = connection

    async def execute(self, statement, params):
        def adapt(value: object) -> object:
            if isinstance(value, datetime):
                return value.isoformat(sep=" ")
            if isinstance(value, date | time):
                return value.isoformat()
            return value

        return self.connection.execute(statement, {k: adapt(v) for k, v in params.items()})


@pytest.fixture
def db() -> Iterator[Connection]:
    engine = create_engine("sqlite://")
    with engine.connect() as connection:
        connection.connection.create_function(  # type: ignore[union-attr]
            "FIELD", -1, lambda value, *options: options.index(value) + 1 if value in options else 0
        )
        for statement in (
            "CREATE TABLE users (id INTEGER PRIMARY KEY, full_name TEXT NOT NULL)",
            "CREATE TABLE sites (id INTEGER PRIMARY KEY, name TEXT NOT NULL)",
            """CREATE TABLE jobs (
                id INTEGER PRIMARY KEY, title TEXT NOT NULL, site_id INTEGER NOT NULL,
                job_date DATE NOT NULL, window_start TIME NOT NULL, window_end TIME NOT NULL,
                priority TEXT NOT NULL DEFAULT 'Normal', assigned_to INTEGER,
                status TEXT NOT NULL)""",
            """CREATE TABLE job_status_history (
                id INTEGER PRIMARY KEY AUTOINCREMENT, job_id INTEGER NOT NULL,
                new_status TEXT NOT NULL, changed_at DATETIME NOT NULL)""",
        ):
            connection.execute(text(statement))
        connection.execute(text("INSERT INTO users VALUES (7, 'Usman Worker')"))
        connection.execute(text("INSERT INTO sites VALUES (1, 'Mill')"))
        yield connection
    engine.dispose()


def add_job(
    db: Connection,
    job_id: int,
    status: str,
    job_date: date = TODAY,
    window_end: time = time(17),
    assigned_to: int | None = None,
    priority: str = "Normal",
    window_start: time = time(8),
) -> None:
    db.execute(
        text(
            "INSERT INTO jobs (id, title, site_id, job_date, window_start, window_end, priority,"
            " assigned_to, status) VALUES (:id, :title, 1, :d, :ws, :we, :p, :a, :s)"
        ),
        {
            "id": job_id,
            "title": f"Job {job_id}",
            "d": job_date.isoformat(),
            "ws": window_start.isoformat(),
            "we": window_end.isoformat(),
            "p": priority,
            "a": assigned_to,
            "s": status,
        },
    )


def add_history(db: Connection, job_id: int, new_status: str, changed_at: datetime) -> None:
    db.execute(
        text("INSERT INTO job_status_history (job_id, new_status, changed_at) VALUES (:j, :s, :t)"),
        {"j": job_id, "s": new_status, "t": changed_at.isoformat(sep=" ")},
    )


async def counts(db: Connection, now: datetime, day: date = TODAY) -> dict[str, int]:
    repository = SqlDashboardRepository(SyncAsAsync(db))  # type: ignore[arg-type]
    return (await repository.get_counts(period(now, day))).model_dump()


NOON = datetime(2026, 12, 16, 12, 0)  # Karachi


async def test_an_empty_database_counts_zero_everywhere(db: Connection) -> None:
    assert await counts(db, NOON) == {
        "completed_today": 0,
        "in_progress": 0,
        "overdue": 0,
        "unassigned": 0,
    }


async def test_completed_today_counts_jobs_completed_inside_the_karachi_day(
    db: Connection,
) -> None:
    # The Karachi day 16 Dec runs from 15 Dec 19:00 UTC to 16 Dec 19:00 UTC (end exclusive).
    for job_id, when in [
        (1, datetime(2026, 12, 15, 18, 59)),  # just before: yesterday in Karachi
        (2, datetime(2026, 12, 15, 19, 0)),  # first minute of today
        (3, datetime(2026, 12, 16, 10, 0)),
        (4, datetime(2026, 12, 16, 18, 59)),  # last minute of today
        (5, datetime(2026, 12, 16, 19, 0)),  # tomorrow in Karachi
    ]:
        add_job(db, job_id, "Completed")
        add_history(db, job_id, "Completed", when)
    add_job(db, 6, "Failed")  # Failed is not Completed
    add_history(db, 6, "Failed", datetime(2026, 12, 16, 10, 0))
    add_job(db, 7, "Started")  # the Started row of a job in progress is not a completion
    add_history(db, 7, "Started", datetime(2026, 12, 16, 10, 0))

    assert (await counts(db, NOON))["completed_today"] == 3


async def test_in_progress_counts_only_started_jobs_on_any_date(db: Connection) -> None:
    add_job(db, 1, "Started")
    add_job(db, 2, "Started", job_date=date(2026, 12, 10))
    add_job(db, 3, "Assigned", assigned_to=7)
    add_job(db, 4, "Completed")
    add_job(db, 5, "Failed")

    assert (await counts(db, NOON))["in_progress"] == 2


async def test_unassigned_is_created_with_a_date_of_today_or_later(db: Connection) -> None:
    add_job(db, 1, "Created", job_date=TODAY)
    add_job(db, 2, "Created", job_date=date(2026, 12, 17))
    add_job(db, 3, "Created", job_date=date(2026, 12, 15))  # past: overdue, not "unassigned"
    add_job(db, 4, "Assigned", assigned_to=7)
    add_job(db, 5, "Failed", job_date=TODAY)

    assert (await counts(db, NOON))["unassigned"] == 2


async def test_overdue_with_a_fixed_clock_at_the_window_end_boundary(db: Connection) -> None:
    add_job(db, 1, "Assigned", window_end=time(10, 0), assigned_to=7)

    at_the_end = datetime(2026, 12, 16, 10, 0, 0)
    one_second_later = datetime(2026, 12, 16, 10, 0, 1)
    one_second_before = datetime(2026, 12, 16, 9, 59, 59)

    assert (await counts(db, one_second_before))["overdue"] == 0
    assert (await counts(db, at_the_end))["overdue"] == 0  # the window has not yet passed
    assert (await counts(db, one_second_later))["overdue"] == 1


async def test_overdue_follows_the_specification_for_every_status_and_date(
    db: Connection,
) -> None:
    now = datetime(2026, 12, 16, 12, 0)
    add_job(db, 1, "Assigned", window_end=time(11), assigned_to=7)  # ended today -> overdue
    add_job(db, 2, "Started", window_end=time(11, 59, 59), assigned_to=7)  # overdue
    add_job(db, 3, "Created", window_end=time(11))  # unassigned and overdue: counted in both
    add_job(db, 4, "Assigned", window_end=time(13), assigned_to=7)  # window still open
    add_job(db, 5, "Assigned", job_date=date(2026, 12, 15), window_end=time(23, 59), assigned_to=7)
    add_job(db, 6, "Assigned", job_date=date(2026, 12, 17), window_end=time(8), assigned_to=7)
    add_job(db, 7, "Completed", window_end=time(9))  # finished: never overdue
    add_job(db, 8, "Failed", job_date=date(2026, 12, 1), window_end=time(9))

    result = await counts(db, now)

    assert result["overdue"] == 4  # jobs 1, 2, 3 and 5
    assert result["unassigned"] == 1  # job 3 is Created and today


async def test_another_date_judges_overdue_at_the_end_of_that_day(db: Connection) -> None:
    add_job(db, 1, "Assigned", window_end=time(23, 0), assigned_to=7)
    add_job(db, 2, "Assigned", job_date=date(2026, 12, 17), window_end=time(8), assigned_to=7)

    end_of_16 = datetime(2026, 12, 17, 0, 0)
    end_of_15 = datetime(2026, 12, 16, 0, 0)

    assert (await counts(db, end_of_16, TODAY))["overdue"] == 1
    assert (await counts(db, end_of_15, date(2026, 12, 15)))["overdue"] == 0


async def test_attention_lists_overdue_first_then_unassigned_in_a_stable_order(
    db: Connection,
) -> None:
    add_job(db, 1, "Created", job_date=date(2026, 12, 17), window_start=time(7))  # unassigned
    add_job(db, 2, "Created", window_start=time(9), window_end=time(18))  # unassigned today
    add_job(db, 3, "Assigned", assigned_to=7, window_start=time(8), window_end=time(9))  # overdue
    add_job(db, 4, "Started", assigned_to=7, job_date=date(2026, 12, 15), priority="Low")
    add_job(db, 5, "Assigned", assigned_to=7, window_end=time(18))  # on time: not listed
    add_job(db, 6, "Completed", window_end=time(9))  # finished: not listed
    add_job(db, 7, "Created", window_start=time(8), window_end=time(9))  # overdue and unassigned
    repository = SqlDashboardRepository(SyncAsAsync(db))  # type: ignore[arg-type]

    jobs, total = await repository.list_attention(period(NOON), 20)

    assert [(job.id, job.reason) for job in jobs] == [
        (4, AttentionReason.OVERDUE),  # 15 Dec comes first
        (3, AttentionReason.OVERDUE),
        (7, AttentionReason.OVERDUE),  # overdue wins over unassigned
        (2, AttentionReason.UNASSIGNED),
        (1, AttentionReason.UNASSIGNED),
    ]
    assert total == 5
    assert jobs[1].assigned_to is not None and jobs[1].assigned_to.full_name == "Usman Worker"
    assert jobs[2].assigned_to is None
    assert jobs[0].site_name == "Mill"


async def test_attention_limit_cuts_the_list_but_the_total_stays_complete(
    db: Connection,
) -> None:
    for job_id in range(1, 8):
        add_job(db, job_id, "Created", job_date=date(2026, 12, 17))
    repository = SqlDashboardRepository(SyncAsAsync(db))  # type: ignore[arg-type]

    jobs, total = await repository.list_attention(period(NOON), 3)

    assert [job.id for job in jobs] == [1, 2, 3]
    assert total == 7


async def test_attention_agrees_with_the_overdue_and_unassigned_counters(db: Connection) -> None:
    add_job(db, 1, "Assigned", assigned_to=7, window_end=time(9))
    add_job(db, 2, "Created", window_end=time(18))
    add_job(db, 3, "Created", window_end=time(9))
    repository = SqlDashboardRepository(SyncAsAsync(db))  # type: ignore[arg-type]

    summary = await repository.get_counts(period(NOON))
    jobs, total = await repository.list_attention(period(NOON), 100)

    reasons = [job.reason for job in jobs]
    assert reasons.count(AttentionReason.OVERDUE) == summary.overdue == 2
    assert total == len(jobs) == 3  # job 3 is in both counters but is listed once
