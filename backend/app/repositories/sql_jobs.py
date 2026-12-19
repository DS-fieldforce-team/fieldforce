"""Hand-written SQL repository for job CRUD."""

from collections.abc import Mapping
from datetime import date, time
from typing import Any

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncConnection

from app.domain.enums import JobPriority, JobStatus, Role
from app.domain.exceptions import NotFoundError
from app.repositories.base import (
    AssignableStaff,
    JobAssignee,
    JobCustomer,
    JobRecord,
    JobSiteDetail,
)
from app.repositories.db_values import time_from_db

JOB_DETAIL_SELECT = """
    SELECT j.id, j.title, j.description, j.job_date, j.window_start, j.window_end,
           j.priority, j.status, j.failure_reason, j.version, j.assigned_to,
           s.id AS site_id, s.name AS site_name, s.address AS site_address,
           s.latitude AS site_latitude, s.longitude AS site_longitude,
           c.id AS customer_id, c.name AS customer_name,
           c.contact_name AS customer_contact_name, c.phone AS customer_phone,
           u.id AS assigned_to_id, u.full_name AS assigned_to_name,
           CASE
               WHEN j.status IN ('Completed', 'Failed') THEN FALSE
               WHEN TIMESTAMP(j.job_date, j.window_end)
                    < DATE_ADD(UTC_TIMESTAMP(), INTERVAL 5 HOUR) THEN TRUE
               ELSE FALSE
           END AS is_overdue
    FROM jobs j
    JOIN sites s ON s.id = j.site_id
    JOIN customers c ON c.id = s.customer_id
    LEFT JOIN users u ON u.id = j.assigned_to
"""

GET_JOB_DETAIL = text(JOB_DETAIL_SELECT + " WHERE j.id = :job_id")

GET_MY_JOBS = text(
    JOB_DETAIL_SELECT
    + """
    WHERE j.assigned_to = :user_id AND j.job_date = :job_date
    ORDER BY j.window_start, FIELD(j.priority, 'Urgent', 'High', 'Normal', 'Low'), j.id
"""
)

JOB_FILTERS = """
    WHERE (:from_date IS NULL OR j.job_date >= :from_date)
      AND (:to_date IS NULL OR j.job_date <= :to_date)
      AND (:status IS NULL OR j.status = :status)
      AND (:assigned_to IS NULL OR j.assigned_to = :assigned_to)
      AND (:unassigned = FALSE OR j.assigned_to IS NULL)
      AND (:overdue = FALSE OR (
            j.status NOT IN ('Completed', 'Failed')
            AND TIMESTAMP(j.job_date, j.window_end) < DATE_ADD(UTC_TIMESTAMP(), INTERVAL 5 HOUR)
      ))
"""

LIST_JOBS = text(
    JOB_DETAIL_SELECT
    + JOB_FILTERS
    + """
    ORDER BY j.job_date, j.window_start,
             FIELD(j.priority, 'Urgent', 'High', 'Normal', 'Low'), j.id
    LIMIT :limit OFFSET :offset
"""
)

# The count shares JOB_FILTERS with the list, so a page's rows and its total always agree.
COUNT_SELECT = "SELECT COUNT(*) FROM jobs j"
COUNT_JOBS = text(COUNT_SELECT + JOB_FILTERS)

SCHEDULE_JOBS = text(
    JOB_DETAIL_SELECT
    + """
    WHERE j.job_date >= :from_date AND j.job_date <= :to_date
    ORDER BY j.job_date, j.window_start,
             FIELD(j.priority, 'Urgent', 'High', 'Normal', 'Low'), j.id
"""
)

SCHEDULE_STAFF = text("""
    SELECT id, full_name
    FROM users
    WHERE role = :role AND is_active = TRUE
    ORDER BY full_name, id
""")

LOCK_SITE = text("""
    SELECT id
    FROM sites
    WHERE id = :site_id
    FOR UPDATE
""")

CREATE_JOB = text("""
    INSERT INTO jobs
        (title, description, site_id, job_date, window_start, window_end,
         priority, assigned_to, status)
    VALUES
        (:title, :description, :site_id, :job_date, :window_start, :window_end,
         :priority, :assigned_to, :status)
""")

INSERT_INITIAL_HISTORY = text("""
    INSERT INTO job_status_history (job_id, old_status, new_status, changed_by, note)
    VALUES (:job_id, NULL, :status, :changed_by, 'Job created')
""")

UPDATE_JOB = text("""
    UPDATE jobs
    SET title = :title,
        description = :description,
        site_id = :site_id,
        job_date = :job_date,
        window_start = :window_start,
        window_end = :window_end,
        priority = :priority,
        assigned_to = :assigned_to,
        status = :new_status,
        version = version + 1
    WHERE id = :job_id
      AND status = :expected_status
      AND status IN ('Created', 'Assigned')
      AND version = :expected_version
""")

INSERT_UPDATE_HISTORY = text("""
    INSERT INTO job_status_history (job_id, old_status, new_status, changed_by, note)
    VALUES (:job_id, :old_status, :new_status, :changed_by, :note)
""")

DELETE_CREATED_JOB = text("""
    DELETE FROM jobs
    WHERE id = :job_id AND status = 'Created'
""")


class SqlJobRepository:
    """JobRepository backed by MySQL."""

    def __init__(self, conn: AsyncConnection) -> None:
        self.conn = conn

    async def list_my_jobs(self, user_id: int, job_date: date) -> list[JobRecord]:
        """Return only this field worker's jobs for the requested date."""
        result = await self.conn.execute(GET_MY_JOBS, {"user_id": user_id, "job_date": job_date})
        return [_job_record(dict(row)) for row in result.mappings()]

    async def list_jobs(
        self,
        from_date: date | None,
        to_date: date | None,
        status: JobStatus | None,
        assigned_to: int | None,
        unassigned: bool,
        limit: int,
        offset: int,
        overdue: bool = False,
    ) -> tuple[list[JobRecord], int]:
        """Return a stable page of jobs matching planner filters."""
        params = {
            "from_date": from_date,
            "to_date": to_date,
            "status": None if status is None else status.value,
            "assigned_to": assigned_to,
            "unassigned": unassigned,
            "overdue": overdue,
        }
        count = await self.conn.execute(COUNT_JOBS, params)
        total_count = int(count.scalar_one())
        result = await self.conn.execute(LIST_JOBS, {**params, "limit": limit, "offset": offset})
        return [_job_record(dict(row)) for row in result.mappings()], total_count

    async def get_schedule(
        self, from_date: date, to_date: date
    ) -> tuple[list[JobRecord], list[AssignableStaff]]:
        """Return range jobs and all active field staff without per-worker queries."""
        jobs_result = await self.conn.execute(
            SCHEDULE_JOBS, {"from_date": from_date, "to_date": to_date}
        )
        staff_result = await self.conn.execute(SCHEDULE_STAFF, {"role": Role.FIELD_STAFF.value})
        jobs = [_job_record(dict(row)) for row in jobs_result.mappings()]
        staff = [AssignableStaff.model_validate(dict(row)) for row in staff_result.mappings()]
        return jobs, staff

    async def get_job_detail(self, job_id: int) -> JobRecord | None:
        """Return a job with its site and customer details."""
        result = await self.conn.execute(GET_JOB_DETAIL, {"job_id": job_id})
        row = result.mappings().first()
        return None if row is None else _job_record(dict(row))

    async def create_job(
        self,
        title: str,
        description: str,
        site_id: int,
        job_date: date,
        window_start: time,
        window_end: time,
        priority: JobPriority,
        assigned_to: int | None,
        changed_by: int,
    ) -> JobRecord | None:
        """Create a job and its initial history row in one transaction."""
        site = await self.conn.execute(LOCK_SITE, {"site_id": site_id})
        if site.first() is None:
            await self.conn.rollback()
            return None
        status = JobStatus.ASSIGNED if assigned_to is not None else JobStatus.CREATED
        try:
            result = await self.conn.execute(
                CREATE_JOB,
                {
                    "title": title,
                    "description": description,
                    "site_id": site_id,
                    "job_date": job_date,
                    "window_start": window_start,
                    "window_end": window_end,
                    "priority": priority.value,
                    "assigned_to": assigned_to,
                    "status": status.value,
                },
            )
            job_id = result.lastrowid
            if job_id is None:
                await self.conn.rollback()
                raise RuntimeError("The database did not return the new job ID.")
            await self.conn.execute(
                INSERT_INITIAL_HISTORY,
                {"job_id": job_id, "status": status.value, "changed_by": changed_by},
            )
            await self.conn.commit()
        except Exception:
            await self.conn.rollback()
            raise
        job = await self.get_job_detail(job_id)
        if job is None:
            raise RuntimeError("The created job could not be loaded.")
        return job

    async def update_job(
        self,
        job_id: int,
        title: str,
        description: str,
        site_id: int,
        job_date: date,
        window_start: time,
        window_end: time,
        priority: JobPriority,
        assigned_to: int | None,
        new_status: JobStatus,
        expected_status: JobStatus,
        expected_version: int,
        previous_assignee: int | None,
        changed_by: int,
    ) -> bool:
        """Update an editable job only when its version and status still match."""
        site = await self.conn.execute(LOCK_SITE, {"site_id": site_id})
        if site.first() is None:
            await self.conn.rollback()
            raise NotFoundError("Site not found.")
        try:
            updated = await self.conn.execute(
                UPDATE_JOB,
                {
                    "job_id": job_id,
                    "title": title,
                    "description": description,
                    "site_id": site_id,
                    "job_date": job_date,
                    "window_start": window_start,
                    "window_end": window_end,
                    "priority": priority.value,
                    "assigned_to": assigned_to,
                    "new_status": new_status.value,
                    "expected_status": expected_status.value,
                    "expected_version": expected_version,
                },
            )
            if updated.rowcount == 0:
                await self.conn.rollback()
                return False
            if expected_status != new_status or previous_assignee != assigned_to:
                await self.conn.execute(
                    INSERT_UPDATE_HISTORY,
                    {
                        "job_id": job_id,
                        "old_status": expected_status.value,
                        "new_status": new_status.value,
                        "changed_by": changed_by,
                        "note": "Assignment updated",
                    },
                )
            await self.conn.commit()
        except Exception:
            await self.conn.rollback()
            raise
        return True

    async def delete_created_job(self, job_id: int) -> bool:
        """Delete a job only while its status is Created."""
        result = await self.conn.execute(DELETE_CREATED_JOB, {"job_id": job_id})
        if result.rowcount == 0:
            await self.conn.rollback()
            return False
        await self.conn.commit()
        return True


def _job_record(row: Mapping[str, Any]) -> JobRecord:
    """Map one joined query row to the shared job record."""
    assigned_to = (
        None
        if row["assigned_to_id"] is None
        else JobAssignee(id=row["assigned_to_id"], full_name=row["assigned_to_name"])
    )
    return JobRecord(
        id=row["id"],
        title=row["title"],
        description=row["description"],
        site=JobSiteDetail(
            id=row["site_id"],
            name=row["site_name"],
            address=row["site_address"],
            latitude=row["site_latitude"],
            longitude=row["site_longitude"],
            customer=JobCustomer(
                id=row["customer_id"],
                name=row["customer_name"],
                contact_name=row["customer_contact_name"],
                phone=row["customer_phone"],
            ),
        ),
        job_date=row["job_date"],
        window_start=time_from_db(row["window_start"]),
        window_end=time_from_db(row["window_end"]),
        priority=JobPriority(row["priority"]),
        assigned_to=assigned_to,
        status=JobStatus(row["status"]),
        failure_reason=row["failure_reason"],
        is_overdue=bool(row["is_overdue"]),
        version=row["version"],
    )
