"""Hand-written SQL for the dashboard: aggregates and the attention list."""

# The statements below join fixed SQL constants defined in this file; no request value is ever
# put into the SQL text (every value is a bound :parameter): the injection warning is a false one.
# ruff: noqa: S608

from datetime import time, timedelta
from typing import Any

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncConnection

from app.domain.enums import AttentionReason, JobPriority, JobStatus
from app.repositories.base import (
    AttentionJob,
    DashboardCounts,
    DashboardPeriod,
    JobAssignee,
)

# Specification section 8. "Overdue" is the same rule as is_overdue in sql_jobs.py (window end
# passed, not Completed/Failed), but judged against :as_of_date/:as_of_time so the clock is
# an input and the test can fix it. It is split into date and time so the job_date index helps.
OVERDUE = """(j.job_date < :as_of_date
              OR (j.job_date = :as_of_date AND j.window_end < :as_of_time))"""
UNASSIGNED = "(j.status = 'Created' AND j.job_date >= :day)"
OPEN_STATUSES = "j.status IN ('Created', 'Assigned', 'Started')"

# One query: three counters scan only the open jobs; "completed today" comes from the
# history row written when a job became Completed (completed jobs have no other timestamp).
GET_COUNTS = text(
    """
    SELECT
        (SELECT COUNT(DISTINCT h.job_id)
         FROM job_status_history h
         WHERE h.new_status = 'Completed'
           AND h.changed_at >= :day_start_utc
           AND h.changed_at < :day_end_utc) AS completed_today,
        COALESCE(SUM(CASE WHEN j.status = 'Started' THEN 1 ELSE 0 END), 0) AS in_progress,
        COALESCE(SUM(CASE WHEN """
    + OVERDUE
    + """ THEN 1 ELSE 0 END), 0) AS overdue,
        COALESCE(SUM(CASE WHEN """
    + UNASSIGNED
    + """ THEN 1 ELSE 0 END), 0) AS unassigned
    FROM jobs j
    WHERE """
    + OPEN_STATUSES
)

# COUNT(*) OVER () counts every matching row before LIMIT, so the total needs no second query.
LIST_ATTENTION = text(
    """
    SELECT j.id, j.title, s.name AS site_name, j.job_date, j.window_start, j.window_end,
           j.status, j.priority, u.id AS assigned_to_id, u.full_name AS assigned_to_name,
           """
    + OVERDUE
    + """ AS is_overdue,
           COUNT(*) OVER () AS total_count
    FROM jobs j
    JOIN sites s ON s.id = j.site_id
    LEFT JOIN users u ON u.id = j.assigned_to
    WHERE """
    + OPEN_STATUSES
    + " AND ("
    + OVERDUE
    + " OR "
    + UNASSIGNED
    + """)
    ORDER BY is_overdue DESC, j.job_date, j.window_start,
             FIELD(j.priority, 'Urgent', 'High', 'Normal', 'Low'), j.id
    LIMIT :limit
"""
)


def _as_time(value: Any) -> time | Any:
    """MySQL TIME columns come back from the driver as timedelta; the model wants a time."""
    if isinstance(value, timedelta):
        seconds = int(value.total_seconds())
        return time(seconds // 3600, seconds % 3600 // 60, seconds % 60)
    return value


def _params(period: DashboardPeriod) -> dict[str, object]:
    return {
        "day": period.day,
        "as_of_date": period.as_of.date(),
        "as_of_time": period.as_of.time(),
        "day_start_utc": period.day_start_utc,
        "day_end_utc": period.day_end_utc,
    }


class SqlDashboardRepository:
    """DashboardRepository backed by MySQL."""

    def __init__(self, conn: AsyncConnection) -> None:
        self.conn = conn

    async def get_counts(self, period: DashboardPeriod) -> DashboardCounts:
        """Return the four counters from one aggregate query."""
        result = await self.conn.execute(GET_COUNTS, _params(period))
        row = result.mappings().one()
        return DashboardCounts(
            completed_today=int(row["completed_today"]),
            in_progress=int(row["in_progress"]),
            overdue=int(row["overdue"]),
            unassigned=int(row["unassigned"]),
        )

    async def list_attention(
        self, period: DashboardPeriod, limit: int
    ) -> tuple[list[AttentionJob], int]:
        """Return the first `limit` overdue/unassigned jobs and the total that match."""
        result = await self.conn.execute(LIST_ATTENTION, {**_params(period), "limit": limit})
        rows = list(result.mappings())
        jobs = [
            AttentionJob(
                id=row["id"],
                title=row["title"],
                site_name=row["site_name"],
                job_date=row["job_date"],
                window_start=_as_time(row["window_start"]),
                window_end=_as_time(row["window_end"]),
                status=JobStatus(row["status"]),
                priority=JobPriority(row["priority"]),
                assigned_to=(
                    None
                    if row["assigned_to_id"] is None
                    else JobAssignee(id=row["assigned_to_id"], full_name=row["assigned_to_name"])
                ),
                reason=AttentionReason.OVERDUE if row["is_overdue"] else AttentionReason.UNASSIGNED,
            )
            for row in rows
        ]
        return jobs, int(rows[0]["total_count"]) if rows else 0
