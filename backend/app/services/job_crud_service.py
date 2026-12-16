"""Job CRUD use cases."""

from datetime import date, time

from app.domain.enums import JobPriority, JobStatus, Role
from app.domain.exceptions import (
    ConcurrencyError,
    ForbiddenError,
    InvalidTransitionError,
    NotFoundError,
    ValidationFailedError,
)
from app.repositories.base import (
    CurrentUser,
    JobRecord,
    JobRepository,
    JobSnapshot,
    JobStatusRepository,
)
from app.schemas.job import CurrentJobOut


class JobCrudService:
    def __init__(self, jobs: JobRepository, statuses: JobStatusRepository) -> None:
        self.jobs = jobs
        self.statuses = statuses

    async def get_job(self, job_id: int, user: CurrentUser) -> JobRecord:
        """Return a job, restricting FieldStaff to their own assignments."""
        job = await self.jobs.get_job_detail(job_id)
        if job is None:
            raise NotFoundError("Job not found.")
        if user.role == Role.FIELD_STAFF and (
            job.assigned_to is None or job.assigned_to.id != user.id
        ):
            raise ForbiddenError("This job is assigned to someone else.")
        return job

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
        user: CurrentUser,
    ) -> JobRecord:
        """Create a job, optionally assigned to an active field worker."""
        await self._validate_assignee(assigned_to)
        job = await self.jobs.create_job(
            title,
            description,
            site_id,
            job_date,
            window_start,
            window_end,
            priority,
            assigned_to,
            user.id,
        )
        if job is None:
            raise NotFoundError("Site not found.")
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
        version: int,
        user: CurrentUser,
    ) -> JobRecord:
        """Update only Created or Assigned jobs using the version the caller saw."""
        snapshot = await self._snapshot(job_id)
        if snapshot.version != version:
            self._raise_concurrency(snapshot)
        self._require_editable(snapshot, "Updated")
        await self._validate_assignee(assigned_to)
        new_status = JobStatus.ASSIGNED if assigned_to is not None else JobStatus.CREATED
        saved = await self.jobs.update_job(
            job_id,
            title,
            description,
            site_id,
            job_date,
            window_start,
            window_end,
            priority,
            assigned_to,
            new_status,
            snapshot.status,
            version,
            snapshot.assigned_to,
            user.id,
        )
        if not saved:
            current = await self._snapshot(job_id)
            if current.version != version:
                self._raise_concurrency(current)
            self._require_editable(current, "Updated")
            self._raise_concurrency(current)
        job = await self.jobs.get_job_detail(job_id)
        if job is None:
            raise RuntimeError("The updated job could not be loaded.")
        return job

    async def delete_job(self, job_id: int) -> None:
        """Delete a job only while it is Created."""
        snapshot = await self._snapshot(job_id)
        if snapshot.status != JobStatus.CREATED:
            raise InvalidTransitionError(snapshot.status.value, "Deleted")
        if not await self.jobs.delete_created_job(job_id):
            current = await self._snapshot(job_id)
            if current.status != JobStatus.CREATED:
                raise InvalidTransitionError(current.status.value, "Deleted")
            self._raise_concurrency(current)

    async def _snapshot(self, job_id: int) -> JobSnapshot:
        snapshot = await self.statuses.get_snapshot(job_id)
        if snapshot is None:
            raise NotFoundError("Job not found.")
        return snapshot

    async def _validate_assignee(self, staff_id: int | None) -> None:
        if staff_id is not None and await self.statuses.get_assignable_staff(staff_id) is None:
            message = "Choose an active field worker."
            raise ValidationFailedError(message, errors={"assignedTo": [message]})

    @staticmethod
    def _require_editable(snapshot: JobSnapshot, action: str) -> None:
        if snapshot.status not in {JobStatus.CREATED, JobStatus.ASSIGNED}:
            raise InvalidTransitionError(snapshot.status.value, action)

    @staticmethod
    def _raise_concurrency(snapshot: JobSnapshot) -> None:
        current = CurrentJobOut.from_snapshot(snapshot).model_dump(mode="json", by_alias=True)
        raise ConcurrencyError(
            "This job was just changed by someone else. Reload it.", current=current
        )
