"""Rules for the field worker's status actions (docs/api-contract.md, status actions)."""

from collections.abc import Callable
from datetime import UTC, date, datetime, timedelta, timezone

from app.domain.enums import JobAction, JobStatus, Role
from app.domain.exceptions import (
    ConcurrencyError,
    ForbiddenError,
    IdempotencyKeyReusedError,
    JobNotTodayError,
    NotFoundError,
    NotOnDutyError,
    ValidationFailedError,
)
from app.repositories.base import CurrentUser, JobForStatus, JobHistoryRecord, JobStatusRepository
from app.schemas.job import CurrentJobOut, JobStatusOut
from app.services.job_state_machine import JobStateMachine

# Asia/Karachi has no daylight saving, so a fixed +5 hours is exact.
BUSINESS_TZ = timezone(timedelta(hours=5), "Asia/Karachi")


def business_today() -> date:
    """Today's date where the company works (job dates are local dates)."""
    return datetime.now(UTC).astimezone(BUSINESS_TZ).date()


class JobService:
    def __init__(
        self, jobs: JobStatusRepository, today: Callable[[], date] = business_today
    ) -> None:
        self.jobs = jobs
        self.today = today

    async def start(
        self, job_id: int, user: CurrentUser, client_request_id: str | None = None
    ) -> JobStatusOut:
        """Assigned -> Started. The worker must be on duty and the job is for today."""
        replay = await self._replay(client_request_id, job_id, user, JobAction.START)
        if replay is not None:
            return replay
        job = await self._own_job(job_id, user)
        new = JobStateMachine.next_status(job.status, JobAction.START)
        if not await self.jobs.is_on_duty(user.id):
            raise NotOnDutyError("Start your duty before starting a job.")
        if job.job_date != self.today():
            raise JobNotTodayError(
                f"This job is for {job.job_date:%d %b}. "
                "You can only start jobs scheduled for today."
            )
        return await self._save(job, new, user, JobAction.START, client_request_id)

    async def complete(
        self, job_id: int, user: CurrentUser, client_request_id: str | None = None
    ) -> JobStatusOut:
        """Started -> Completed. A report must exist."""
        replay = await self._replay(client_request_id, job_id, user, JobAction.COMPLETE)
        if replay is not None:
            return replay
        job = await self._own_job(job_id, user)
        new = JobStateMachine.next_status(job.status, JobAction.COMPLETE)
        if not await self.jobs.has_report(job.id):
            message = "Submit the job report (photos and signature) before completing."
            raise ValidationFailedError(message, errors={"report": [message]})
        return await self._save(job, new, user, JobAction.COMPLETE, client_request_id)

    async def fail(
        self, job_id: int, user: CurrentUser, reason: str, client_request_id: str | None = None
    ) -> JobStatusOut:
        """Started -> Failed, with the reason the worker gave."""
        replay = await self._replay(client_request_id, job_id, user, JobAction.FAIL, reason)
        if replay is not None:
            return replay
        job = await self._own_job(job_id, user)
        new = JobStateMachine.next_status(job.status, JobAction.FAIL)
        return await self._save(job, new, user, JobAction.FAIL, client_request_id, reason)

    async def assign(
        self, job_id: int, staff_id: int, version: int, user: CurrentUser
    ) -> JobStatusOut:
        """Created -> Assigned, or Assigned -> Assigned (reassign), to an active field worker."""
        job = await self._job(job_id)
        action = JobAction.REASSIGN if job.status == JobStatus.ASSIGNED else JobAction.ASSIGN
        new = JobStateMachine.next_status(job.status, action)
        staff = await self.jobs.get_assignable_staff(staff_id)
        if staff is None:
            message = "Choose an active field worker."
            raise ValidationFailedError(message, errors={"staffId": [message]})
        if job.status == JobStatus.ASSIGNED and job.assigned_to == staff.id:
            return JobStatusOut(id=job.id, status=job.status)  # already true: write nothing
        note = f"Assigned to {staff.full_name}"
        saved = await self.jobs.change_assignment(
            job.id, job.status, new, staff.id, version, user.id, note
        )
        await self._require_saved(saved, job.id)
        return JobStatusOut(id=job.id, status=new)

    async def unassign(self, job_id: int, version: int, user: CurrentUser) -> JobStatusOut:
        """Assigned -> Created, with nobody assigned."""
        job = await self._job(job_id)
        new = JobStateMachine.next_status(job.status, JobAction.UNASSIGN)
        saved = await self.jobs.change_assignment(
            job.id, job.status, new, None, version, user.id, "Unassigned"
        )
        await self._require_saved(saved, job.id)
        return JobStatusOut(id=job.id, status=new)

    async def get_history(self, job_id: int, user: CurrentUser) -> list[JobHistoryRecord]:
        """Return a job's status history to planners or its assigned field worker."""
        job = await self._job(job_id)
        if user.role == Role.FIELD_STAFF and job.assigned_to != user.id:
            raise ForbiddenError("This job is assigned to someone else.")
        return await self.jobs.get_history(job_id)

    async def _job(self, job_id: int) -> JobForStatus:
        job = await self.jobs.get_job(job_id)
        if job is None:
            raise NotFoundError("Job not found.")
        return job

    async def _own_job(self, job_id: int, user: CurrentUser) -> JobForStatus:
        job = await self._job(job_id)
        if job.assigned_to != user.id:
            raise ForbiddenError("This job is assigned to someone else.")
        return job

    async def _replay(
        self,
        client_request_id: str | None,
        job_id: int,
        user: CurrentUser,
        action: JobAction,
        reason: str | None = None,
    ) -> JobStatusOut | None:
        """If this id was already used for this very request, return the first answer.

        The same id for anything else (another worker, job, action or reason) is refused:
        never hand one person's answer to a different request.
        """
        if client_request_id is None:
            return None
        prior = await self.jobs.get_action_request(client_request_id)
        if prior is None:
            return None
        same = (prior.user_id, prior.job_id, prior.action, prior.failure_reason) == (
            user.id,
            job_id,
            action,
            reason,
        )
        if not same:
            raise IdempotencyKeyReusedError(
                "This request id was already used for a different request."
            )
        return JobStatusOut(
            id=prior.job_id, status=prior.result_status, failure_reason=prior.failure_reason
        )

    async def _save(
        self,
        job: JobForStatus,
        new: JobStatus,
        user: CurrentUser,
        action: JobAction,
        client_request_id: str | None,
        reason: str | None = None,
    ) -> JobStatusOut:
        saved = await self.jobs.change_status(
            job.id, job.status, new, user.id, reason, action, client_request_id
        )
        if not saved:
            # Two identical requests at once: the loser gets the winner's answer.
            replay = await self._replay(client_request_id, job.id, user, action, reason)
            if replay is not None:
                return replay
        await self._require_saved(saved, job.id)
        return JobStatusOut(id=job.id, status=new, failure_reason=reason)

    async def _require_saved(self, saved: bool, job_id: int) -> None:
        """The repository saves nothing if the job changed in the meantime: say what changed."""
        if saved:
            return
        snapshot = await self.jobs.get_snapshot(job_id)
        current = {}
        if snapshot is not None:
            current = {
                "current": CurrentJobOut.from_snapshot(snapshot).model_dump(
                    mode="json", by_alias=True
                )
            }
        raise ConcurrencyError("This job was just changed by someone else. Reload it.", **current)
