from typing import Any

from sqlalchemy import TextClause, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncConnection

from app.domain.enums import JobAction, JobStatus, Role
from app.repositories.base import (
    ActionRequest,
    AssignableStaff,
    JobForStatus,
    JobHistoryRecord,
    JobSnapshot,
)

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

GET_JOB_HISTORY = text("""
    SELECT h.old_status, h.new_status, u.full_name AS changed_by, h.changed_at, h.note
    FROM job_status_history h
    JOIN users u ON u.id = h.changed_by
    WHERE h.job_id = :job_id
    ORDER BY h.id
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


GET_ACTION_REQUEST = text("""
    SELECT client_request_id, user_id, job_id, action, result_status, failure_reason
    FROM job_action_requests
    WHERE client_request_id = :client_request_id
""")

# Written in the same transaction as the status change, so the answer is remembered
# exactly when the change is saved. The primary key refuses a second use of the id.
INSERT_ACTION_REQUEST = text("""
    INSERT INTO job_action_requests
        (client_request_id, user_id, job_id, action, result_status, failure_reason)
    VALUES
        (:client_request_id, :user_id, :job_id, :action, :result_status, :failure_reason)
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

    async def get_history(self, job_id: int) -> list[JobHistoryRecord]:
        """Return history in insertion order, including each actor's display name."""
        result = await self.conn.execute(GET_JOB_HISTORY, {"job_id": job_id})
        return [JobHistoryRecord.model_validate(dict(row)) for row in result.mappings()]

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
        action: JobAction,
        client_request_id: str | None = None,
    ) -> bool:
        """Set the new status and write the history row in one transaction.

        With a `client_request_id` the request is remembered in the same transaction.
        """
        params = {
            "job_id": job_id,
            "old": old.value,
            "new": new.value,
            "changed_by": changed_by,
            "failure_reason": failure_reason,
        }
        request = None
        if client_request_id is not None:
            request = {
                "client_request_id": client_request_id,
                "user_id": changed_by,
                "job_id": job_id,
                "action": action.value,
                "result_status": new.value,
                "failure_reason": failure_reason,
            }
        return await self._update_and_log(
            UPDATE_STATUS, params, note=failure_reason, request=request
        )

    async def get_action_request(self, client_request_id: str) -> ActionRequest | None:
        """Return the action already done under this id, or None."""
        result = await self.conn.execute(
            GET_ACTION_REQUEST, {"client_request_id": client_request_id}
        )
        row = result.mappings().first()
        return None if row is None else ActionRequest.model_validate(dict(row))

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
        self,
        update: TextClause,
        params: dict[str, Any],
        note: str | None,
        request: dict[str, Any] | None = None,
    ) -> bool:
        """Run the guarded update, the history insert and the request memo together, or none."""
        try:
            updated = await self.conn.execute(update, params)
            if updated.rowcount == 0:
                await self.conn.rollback()
                return False
            history = {k: params[k] for k in ("job_id", "old", "new", "changed_by")}
            await self.conn.execute(INSERT_HISTORY, {**history, "note": note})
            if request is not None:
                try:
                    await self.conn.execute(INSERT_ACTION_REQUEST, request)
                except IntegrityError:
                    # The id was used a moment ago by another request: change nothing.
                    await self.conn.rollback()
                    return False
            await self.conn.commit()
        except Exception:
            await self.conn.rollback()
            raise
        return True
