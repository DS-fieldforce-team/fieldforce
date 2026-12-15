from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncConnection

from app.domain.enums import JobStatus
from app.repositories.base import JobForStatus

GET_JOB = text("""
    SELECT id, status, assigned_to, job_date
    FROM jobs
    WHERE id = :job_id
""")

IS_ON_DUTY = text("""
    SELECT EXISTS (
        SELECT 1 FROM duty_sessions WHERE user_id = :user_id AND ended_at IS NULL
    )
""")

HAS_REPORT = text("""
    SELECT EXISTS (SELECT 1 FROM job_reports WHERE job_id = :job_id)
""")

# The "AND status = :old" guard makes a second, simultaneous request change nothing.
UPDATE_STATUS = text("""
    UPDATE jobs
    SET status = :new, failure_reason = :failure_reason, version = version + 1
    WHERE id = :job_id AND status = :old
""")

INSERT_HISTORY = text("""
    INSERT INTO job_status_history (job_id, old_status, new_status, changed_by, note)
    VALUES (:job_id, :old, :new, :changed_by, :note)
""")


class SqlJobStatusRepository:
    """JobStatusRepository backed by MySQL."""

    def __init__(self, conn: AsyncConnection) -> None:
        self.conn = conn

    async def get_job(self, job_id: int) -> JobForStatus | None:
        """Return the job, or None if it does not exist."""
        result = await self.conn.execute(GET_JOB, {"job_id": job_id})
        row = result.mappings().first()
        return None if row is None else JobForStatus.model_validate(dict(row))

    async def is_on_duty(self, user_id: int) -> bool:
        """True if the user has an open duty session."""
        result = await self.conn.execute(IS_ON_DUTY, {"user_id": user_id})
        return bool(result.scalar_one())

    async def has_report(self, job_id: int) -> bool:
        """True if a report was submitted for the job."""
        result = await self.conn.execute(HAS_REPORT, {"job_id": job_id})
        return bool(result.scalar_one())

    async def change_status(
        self,
        job_id: int,
        old: JobStatus,
        new: JobStatus,
        changed_by: int,
        failure_reason: str | None,
    ) -> bool:
        """Set the new status and write the history row in one transaction."""
        try:
            updated = await self.conn.execute(
                UPDATE_STATUS,
                {
                    "job_id": job_id,
                    "old": old.value,
                    "new": new.value,
                    "failure_reason": failure_reason,
                },
            )
            if updated.rowcount == 0:
                await self.conn.rollback()
                return False
            await self.conn.execute(
                INSERT_HISTORY,
                {
                    "job_id": job_id,
                    "old": old.value,
                    "new": new.value,
                    "changed_by": changed_by,
                    "note": failure_reason,
                },
            )
            await self.conn.commit()
        except Exception:
            await self.conn.rollback()
            raise
        return True
