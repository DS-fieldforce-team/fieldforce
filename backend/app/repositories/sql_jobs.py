"""Hand-written SQL repository for job CRUD."""

from datetime import date, time

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncConnection

from app.domain.enums import JobPriority, JobStatus
from app.domain.exceptions import NotFoundError
from app.repositories.base import (
    JobAssignee,
    JobCustomer,
    JobRecord,
    JobSiteDetail,
)

GET_JOB_DETAIL = text("""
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
    WHERE j.id = :job_id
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

    async def get_job_detail(self, job_id: int) -> JobRecord | None:
        """Return a job with its site and customer details."""
        result = await self.conn.execute(GET_JOB_DETAIL, {"job_id": job_id})
        row = result.mappings().first()
        if row is None:
            return None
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
            window_start=row["window_start"],
            window_end=row["window_end"],
            priority=JobPriority(row["priority"]),
            assigned_to=assigned_to,
            status=JobStatus(row["status"]),
            failure_reason=row["failure_reason"],
            is_overdue=bool(row["is_overdue"]),
            version=row["version"],
        )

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
