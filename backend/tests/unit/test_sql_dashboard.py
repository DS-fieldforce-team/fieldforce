from datetime import date, datetime, time, timedelta
from types import SimpleNamespace

from app.domain.enums import AttentionReason, JobPriority, JobStatus
from app.repositories.base import DashboardPeriod
from app.repositories.sql_dashboard import (
    GET_COUNTS,
    LIST_ATTENTION,
    SqlDashboardRepository,
)

PERIOD = DashboardPeriod(
    day=date(2026, 12, 16),
    as_of=datetime(2026, 12, 16, 9, 30),
    day_start_utc=datetime(2026, 12, 15, 19, 0),
    day_end_utc=datetime(2026, 12, 16, 19, 0),
)
EXPECTED_PARAMS = {
    "day": date(2026, 12, 16),
    "as_of_date": date(2026, 12, 16),
    "as_of_time": time(9, 30),
    "day_start_utc": datetime(2026, 12, 15, 19, 0),
    "day_end_utc": datetime(2026, 12, 16, 19, 0),
}


class FakeConnection:
    def __init__(self, rows: list[dict[str, object]]) -> None:
        self.rows = rows
        self.calls: list[tuple[object, dict[str, object]]] = []

    async def execute(self, statement, params):
        self.calls.append((statement, params))
        return SimpleNamespace(mappings=lambda: SimpleNamespace(one=lambda: self.rows[0]))


class RowsConnection(FakeConnection):
    async def execute(self, statement, params):
        self.calls.append((statement, params))
        return SimpleNamespace(mappings=lambda: iter(self.rows))


def attention_row(job_id: int, is_overdue: int, assignee: int | None, total: int) -> dict:
    return {
        "id": job_id,
        "title": f"Job {job_id}",
        "site_name": "Mill",
        "job_date": date(2026, 12, 16),
        "window_start": time(8),
        "window_end": time(9),
        "status": "Created" if assignee is None else "Assigned",
        "priority": "High",
        "assigned_to_id": assignee,
        "assigned_to_name": None if assignee is None else "Usman Worker",
        "is_overdue": is_overdue,
        "total_count": total,
    }


async def test_counts_come_from_one_aggregate_query_with_the_period_as_parameters() -> None:
    row = {"completed_today": 2, "in_progress": "3", "overdue": 4, "unassigned": 5}
    connection = FakeConnection([row])
    repository = SqlDashboardRepository(connection)  # type: ignore[arg-type]

    counts = await repository.get_counts(PERIOD)

    assert len(connection.calls) == 1
    assert connection.calls[0] == (GET_COUNTS, EXPECTED_PARAMS)
    assert counts.model_dump() == {
        "completed_today": 2,
        "in_progress": 3,
        "overdue": 4,
        "unassigned": 5,
    }


def test_counts_sql_uses_the_definitions_in_specification_section_8() -> None:
    sql = " ".join(str(GET_COUNTS).split())

    assert "SUM(CASE WHEN j.status = 'Started' THEN 1 ELSE 0 END)" in sql
    assert "(j.status = 'Created' AND j.job_date >= :day)" in sql
    assert "j.job_date < :as_of_date" in sql
    assert "j.window_end < :as_of_time" in sql
    assert "h.new_status = 'Completed'" in sql
    assert "h.changed_at >= :day_start_utc" in sql
    assert "h.changed_at < :day_end_utc" in sql
    assert "j.status IN ('Created', 'Assigned', 'Started')" in sql
    assert "SELECT *" not in sql
    assert "UTC_TIMESTAMP" not in sql  # the clock is a parameter, never the database's


async def test_attention_maps_rows_and_takes_the_total_from_the_first_row() -> None:
    connection = RowsConnection([attention_row(1, 1, 7, 12), attention_row(2, 0, None, 12)])
    repository = SqlDashboardRepository(connection)  # type: ignore[arg-type]

    jobs, total = await repository.list_attention(PERIOD, 2)

    assert connection.calls == [(LIST_ATTENTION, {**EXPECTED_PARAMS, "limit": 2})]
    assert total == 12
    assert [job.reason for job in jobs] == [AttentionReason.OVERDUE, AttentionReason.UNASSIGNED]
    assert jobs[0].assigned_to is not None and jobs[0].assigned_to.full_name == "Usman Worker"
    assert jobs[1].assigned_to is None
    assert jobs[1].status == JobStatus.CREATED
    assert jobs[1].priority == JobPriority.HIGH


async def test_attention_with_no_rows_is_empty_with_a_zero_total() -> None:
    repository = SqlDashboardRepository(RowsConnection([]))  # type: ignore[arg-type]

    assert await repository.list_attention(PERIOD, 20) == ([], 0)


def test_attention_sql_is_bounded_ordered_and_selects_named_columns() -> None:
    sql = " ".join(str(LIST_ATTENTION).split())

    assert "LIMIT :limit" in sql
    assert "ORDER BY is_overdue DESC, j.job_date, j.window_start," in sql
    assert sql.rstrip().endswith("j.id LIMIT :limit")
    assert "COUNT(*) OVER () AS total_count" in sql
    assert "JOIN sites s ON s.id = j.site_id" in sql
    assert "LEFT JOIN users u ON u.id = j.assigned_to" in sql
    assert "SELECT *" not in sql
    assert "j.status IN ('Created', 'Assigned', 'Started')" in sql


async def test_attention_accepts_mysql_time_columns_that_the_driver_returns_as_timedelta() -> None:
    row = attention_row(1, 1, None, 1)
    row["window_start"] = timedelta(hours=8)
    row["window_end"] = timedelta(hours=9, minutes=30)
    repository = SqlDashboardRepository(RowsConnection([row]))  # type: ignore[arg-type]

    jobs, _ = await repository.list_attention(PERIOD, 20)

    assert (jobs[0].window_start, jobs[0].window_end) == (time(8), time(9, 30))
