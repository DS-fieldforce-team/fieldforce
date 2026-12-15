"""Rules for the field worker's status actions (docs/api-contract.md, status actions)."""

from collections.abc import Callable
from datetime import UTC, date, datetime, timedelta, timezone

from app.domain.enums import JobAction, JobStatus
from app.domain.exceptions import (
    ConcurrencyError,
    ForbiddenError,
    JobNotTodayError,
    NotFoundError,
    NotOnDutyError,
    ValidationFailedError,
)
from app.repositories.base import CurrentUser, JobForStatus, JobStatusRepository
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

    async def start(self, job_id: int, user: CurrentUser) -> JobStatusOut:
        """Assigned -> Started. The worker must be on duty and the job is for today."""
        job = await self._own_job(job_id, user)
        new = JobStateMachine.next_status(job.status, JobAction.START)
        if not await self.jobs.is_on_duty(user.id):
            raise NotOnDutyError("Start your duty before starting a job.")
        if job.job_date != self.today():
            raise JobNotTodayError(
                f"This job is for {job.job_date:%d %b}. "
                "You can only start jobs scheduled for today."
            )
        return await self._save(job, new, user)

    async def complete(self, job_id: int, user: CurrentUser) -> JobStatusOut:
        """Started -> Completed. A report must exist."""
        job = await self._own_job(job_id, user)
        new = JobStateMachine.next_status(job.status, JobAction.COMPLETE)
        if not await self.jobs.has_report(job.id):
            message = "Submit the job report (photos and signature) before completing."
            raise ValidationFailedError(message, errors={"report": [message]})
        return await self._save(job, new, user)

    async def fail(self, job_id: int, user: CurrentUser, reason: str) -> JobStatusOut:
        """Started -> Failed, with the reason the worker gave."""
        job = await self._own_job(job_id, user)
        new = JobStateMachine.next_status(job.status, JobAction.FAIL)
        return await self._save(job, new, user, reason)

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

    async def _save(
        self, job: JobForStatus, new: JobStatus, user: CurrentUser, reason: str | None = None
    ) -> JobStatusOut:
        saved = await self.jobs.change_status(job.id, job.status, new, user.id, reason)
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
