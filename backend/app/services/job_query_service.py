"""Planner job query use cases."""

from datetime import date

from app.domain.enums import JobStatus
from app.domain.exceptions import ValidationFailedError
from app.repositories.base import AssignableStaff, JobRecord, JobRepository


class JobQueryService:
    def __init__(self, jobs: JobRepository) -> None:
        self.jobs = jobs

    async def list_jobs(
        self,
        from_date: date | None,
        to_date: date | None,
        status: JobStatus | None,
        assigned_to: int | None,
        unassigned: bool,
        page: int,
        page_size: int,
        overdue: bool = False,
    ) -> tuple[list[JobRecord], int]:
        """Return one page of jobs matching planner filters."""
        self._validate_date_range(from_date, to_date)
        if unassigned and assigned_to is not None:
            message = "Choose either assignedTo or unassigned, not both."
            raise ValidationFailedError(
                message,
                errors={"assignedTo": [message], "unassigned": [message]},
            )
        return await self.jobs.list_jobs(
            from_date,
            to_date,
            status,
            assigned_to,
            unassigned,
            page_size,
            (page - 1) * page_size,
            overdue,
        )

    async def list_my_jobs(self, user_id: int, job_date: date) -> list[JobRecord]:
        """Return the authenticated field worker's jobs for the requested date."""
        return await self.jobs.list_my_jobs(user_id, job_date)

    async def get_schedule(
        self, from_date: date, to_date: date
    ) -> tuple[list[JobRecord], list[AssignableStaff]]:
        """Return jobs and active field staff for a bounded schedule range."""
        self._validate_date_range(from_date, to_date)
        return await self.jobs.get_schedule(from_date, to_date)

    @staticmethod
    def _validate_date_range(from_date: date | None, to_date: date | None) -> None:
        if from_date is not None and to_date is not None and from_date > to_date:
            message = "from must be on or before to."
            raise ValidationFailedError(message, errors={"from": [message], "to": [message]})
