from typing import Any

from sqlalchemy import TextClause, text
from sqlalchemy.ext.asyncio import AsyncConnection

from app.domain.enums import JobStatus, Role
from app.repositories.base import AssignableStaff, JobForStatus, JobSnapshot

GET_JOB = text("""
    SELECT id, status, assigned_to, job_date
    FROM jobs
    WHERE id = :job_id
""")

GET_SNAPSHOT = text("""
    SELECT j.id, j.status, j.version, j.assigned_to,
           a.full_name AS assigned_to_name,
           c.full_name AS last_changed_by,
           h.changed_at AS last_changed_at,
           h.note AS last_note
    FROM jobs j
    LEFT JOIN users a ON a.id = j.assigned_to
    LEFT JOIN job_status_history h
           ON h.id = (SELECT MAX(id) FROM job_status_history WHERE job_id = j.id)
    LEFT JOIN users c ON c.id = h.changed_by
    WHERE j.id = :job_id
""")

GET_ASSIGNABLE_STAFF = text("""
    SELECT id, full_name
    FROM users
    WHERE id = :staff_id AND role = :role AND is_active = TRUE
""")

IS_ON_DUTY = text("""
    SELECT EXISTS (
        SELECT 1 FROM duty_sessions WHERE user_id = :user_id AND ended_at IS NULL
    )
""")

HAS_REPORT = text("""
    SELECT EXISTS (SELECT 1 FROM job_reports WHERE job_id = :job_id)
""")

# The guards make a simultaneous or stale request change nothing: the status must be
# unchanged, and the worker acting must still be the assignee.
UPDATE_STATUS = text("""
    UPDATE jobs
    SET status = :new, failure_reason = :failure_reason, version = version + 1
    WHERE id = :job_id AND status = :old AND assigned_to = :changed_by
""")

# Also guarded by the version the planner saw (optimistic locking).
UPDATE_ASSIGNMENT = text("""
    UPDATE jobs
    SET assigned_to = :assigned_to, status = :new, version = version + 1
    WHERE id = :job_id AND status = :old AND version = :expected_version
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

    async def get_snapshot(self, job_id: int) -> JobSnapshot | None:
        """Return the job's current state and last history row, or None if it is gone."""
        result = await self.conn.execute(GET_SNAPSHOT, {"job_id": job_id})
        row = result.mappings().first()
        return None if row is None else JobSnapshot.model_validate(dict(row))

    async def get_assignable_staff(self, staff_id: int) -> AssignableStaff | None:
        """Return the user if they are an active FieldStaff, else None."""
        params = {"staff_id": staff_id, "role": Role.FIELD_STAFF.value}
        result = await self.conn.execute(GET_ASSIGNABLE_STAFF, params)
        row = result.mappings().first()
        return None if row is None else AssignableStaff.model_validate(dict(row))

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
        params = {
            "job_id": job_id,
            "old": old.value,
            "new": new.value,
            "changed_by": changed_by,
            "failure_reason": failure_reason,
        }
        return await self._update_and_log(UPDATE_STATUS, params, note=failure_reason)

    async def change_assignment(
        self,
        job_id: int,
        old: JobStatus,
        new: JobStatus,
        assigned_to: int | None,
        expected_version: int,
        changed_by: int,
        note: str,
    ) -> bool:
        """Set the worker and status and write the history row in one transaction."""
        params = {
            "job_id": job_id,
            "old": old.value,
            "new": new.value,
            "assigned_to": assigned_to,
            "expected_version": expected_version,
            "changed_by": changed_by,
        }
        return await self._update_and_log(UPDATE_ASSIGNMENT, params, note=note)

    async def _update_and_log(
        self, update: TextClause, params: dict[str, Any], note: str | None
    ) -> bool:
        """Run the guarded update and the history insert together, or neither."""
        try:
            updated = await self.conn.execute(update, params)
            if updated.rowcount == 0:
                await self.conn.rollback()
                return False
            history = {k: params[k] for k in ("job_id", "old", "new", "changed_by")}
            await self.conn.execute(INSERT_HISTORY, {**history, "note": note})
            await self.conn.commit()
        except Exception:
            await self.conn.rollback()
            raise
        return True
