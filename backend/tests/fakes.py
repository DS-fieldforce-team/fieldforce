from dataclasses import dataclass, field
from datetime import date

import bcrypt

from app.domain.enums import JobAction, JobStatus, Role
from app.repositories.base import (
    ActionRequest,
    AssignableStaff,
    AuthUser,
    CurrentUser,
    JobForStatus,
    JobSnapshot,
    LoginUser,
)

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
    requests: dict[str, ActionRequest] = field(default_factory=dict)
    # An identical request that wins the race: it is saved at the moment ours is refused.
    lose_race_to: ActionRequest | None = None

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
        action: JobAction,
        client_request_id: str | None = None,
    ) -> bool:
        if self.lose_race_to is not None:
            self.requests[self.lose_race_to.client_request_id] = self.lose_race_to
            return False
        if not self.still_in_old_status:
            return False
        self.changes.append((job_id, old, new, changed_by, failure_reason))
        self.jobs[job_id] = self.jobs[job_id].model_copy(update={"status": new})
        if client_request_id is not None:
            self.requests[client_request_id] = ActionRequest(
                client_request_id=client_request_id,
                user_id=changed_by,
                job_id=job_id,
                action=action,
                result_status=new,
                failure_reason=failure_reason,
            )
        return True

    async def get_action_request(self, client_request_id: str) -> ActionRequest | None:
        return self.requests.get(client_request_id)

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


PASSWORD = "Correct-Horse-1"  # noqa: S105 - a test password


def hash_for_tests(password: str) -> str:
    """A real bcrypt hash at the cheapest cost, so the tests stay fast."""
    return bcrypt.hashpw(password.encode(), bcrypt.gensalt(rounds=4)).decode()


def login_user(
    user_id: int = 4, role: Role = Role.FIELD_STAFF, is_active: bool = True, token_version: int = 0
) -> LoginUser:
    return LoginUser(
        id=user_id,
        full_name="Usman Field",
        email="usman@fieldforce.test",
        role=role,
        is_active=is_active,
        token_version=token_version,
        password_hash=hash_for_tests(PASSWORD),
    )


@dataclass
class FakeUserRepository:
    """In-memory UserRepository."""

    users: dict[int, LoginUser] = field(default_factory=lambda: {4: login_user()})

    async def get_for_login(self, email: str) -> LoginUser | None:
        return next((u for u in self.users.values() if u.email == email), None)

    async def get_auth_user(self, user_id: int) -> AuthUser | None:
        user = self.users.get(user_id)
        return None if user is None else AuthUser.model_validate(user.model_dump())

    async def bump_token_version(self, user_id: int) -> None:
        user = self.users[user_id]
        self.users[user_id] = user.model_copy(update={"token_version": user.token_version + 1})

    async def change_own_password(self, user_id: int, password_hash: str) -> bool:
        user = self.users.get(user_id)
        if user is None:
            return False
        self.users[user_id] = user.model_copy(
            update={
                "password_hash": password_hash,
                "must_change_password": False,
                "token_version": user.token_version + 1,
            }
        )
        return True
