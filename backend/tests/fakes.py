from dataclasses import dataclass, field
from datetime import date

from app.domain.enums import JobStatus, Role
from app.repositories.base import AssignableStaff, CurrentUser, JobForStatus, JobSnapshot

TODAY = date(2026, 12, 15)
WORKER = CurrentUser(
    id=7, full_name="Usman Worker", email="usman@fieldforce.test", role=Role.FIELD_STAFF
)
PLANNER = CurrentUser(
    id=2, full_name="Sana Planner", email="sana@fieldforce.test", role=Role.PLANNER
)
OTHER_WORKER = CurrentUser(
    id=8, full_name="Bilal Worker", email="bilal@fieldforce.test", role=Role.FIELD_STAFF
)


@dataclass
class FakeJobStatusRepository:
    """In-memory JobStatusRepository. `changes` records every saved status change."""

    jobs: dict[int, JobForStatus] = field(default_factory=dict)
    on_duty: bool = True
    report_exists: bool = True
    still_in_old_status: bool = True
    snapshot: JobSnapshot | None = None
    staff: dict[int, AssignableStaff] = field(
        default_factory=lambda: {
            WORKER.id: AssignableStaff(id=WORKER.id, full_name=WORKER.full_name)
        }
    )
    assignments: list[tuple[int, JobStatus, JobStatus, int | None, int, int, str]] = field(
        default_factory=list
    )
    changes: list[tuple[int, JobStatus, JobStatus, int, str | None]] = field(default_factory=list)

    def add_job(
        self,
        status: JobStatus,
        assigned_to: int | None = WORKER.id,
        job_date: date = TODAY,
        job_id: int = 1,
    ) -> int:
        self.jobs[job_id] = JobForStatus(
            id=job_id, status=status, assigned_to=assigned_to, job_date=job_date
        )
        return job_id

    async def get_job(self, job_id: int) -> JobForStatus | None:
        return self.jobs.get(job_id)

    async def is_on_duty(self, user_id: int) -> bool:
        return self.on_duty

    async def has_report(self, job_id: int) -> bool:
        return self.report_exists

    async def change_status(
        self,
        job_id: int,
        old: JobStatus,
        new: JobStatus,
        changed_by: int,
        failure_reason: str | None,
    ) -> bool:
        if not self.still_in_old_status:
            return False
        self.changes.append((job_id, old, new, changed_by, failure_reason))
        return True

    async def get_assignable_staff(self, staff_id: int) -> AssignableStaff | None:
        return self.staff.get(staff_id)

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
        if not self.still_in_old_status:
            return False
        self.assignments.append((job_id, old, new, assigned_to, expected_version, changed_by, note))
        return True

    async def get_snapshot(self, job_id: int) -> JobSnapshot | None:
        return self.snapshot
