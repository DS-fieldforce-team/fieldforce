"""Repository interfaces. Unit tests pass fakes that satisfy these."""

from datetime import date, datetime, time
from typing import Protocol

from pydantic import BaseModel, ConfigDict

from app.domain.enums import AttentionReason, JobAction, JobPriority, JobStatus, Role


class CurrentUser(BaseModel):
    """The authenticated user, as routes and services see them."""

    model_config = ConfigDict(frozen=True)

    id: int
    full_name: str
    email: str
    role: Role
    must_change_password: bool = False


class AuthUser(CurrentUser):
    """A user as the login checks need them: with the revocation counter and active flag."""

    is_active: bool
    token_version: int


class LoginUser(AuthUser):
    """A user plus the password hash. Only the login service ever sees the hash."""

    password_hash: str


class ManagedUser(BaseModel):
    """A user record shown by the user-management API."""

    model_config = ConfigDict(frozen=True)

    id: int
    full_name: str
    email: str
    role: Role
    is_active: bool


class CustomerSite(BaseModel):
    """A site included in a customer detail response."""

    model_config = ConfigDict(frozen=True)

    id: int
    name: str
    address: str
    latitude: float
    longitude: float


class Customer(BaseModel):
    """A customer record, optionally with its sites."""

    model_config = ConfigDict(frozen=True)

    id: int
    name: str
    contact_name: str
    phone: str
    email: str
    sites: list[CustomerSite] | None = None


class Site(BaseModel):
    """A site belonging to a customer."""

    model_config = ConfigDict(frozen=True)

    id: int
    customer_id: int
    name: str
    address: str
    latitude: float
    longitude: float


class JobCustomer(BaseModel):
    model_config = ConfigDict(frozen=True)

    id: int
    name: str
    contact_name: str
    phone: str


class JobSiteDetail(BaseModel):
    model_config = ConfigDict(frozen=True)

    id: int
    name: str
    address: str
    latitude: float
    longitude: float
    customer: JobCustomer


class JobAssignee(BaseModel):
    model_config = ConfigDict(frozen=True)

    id: int
    full_name: str


class JobRecord(BaseModel):
    model_config = ConfigDict(frozen=True)

    id: int
    title: str
    description: str
    site: JobSiteDetail
    job_date: date
    window_start: time
    window_end: time
    priority: JobPriority
    assigned_to: JobAssignee | None
    status: JobStatus
    failure_reason: str | None
    is_overdue: bool
    version: int


class AssignableStaff(BaseModel):
    """An active field worker a job can be given to."""

    model_config = ConfigDict(frozen=True)

    id: int
    full_name: str


class UserRepository(Protocol):
    """Queries on the users table."""

    async def get_for_login(self, email: str) -> LoginUser | None:
        """Return the user with this email, or None."""
        ...

    async def get_auth_user(self, user_id: int) -> AuthUser | None:
        """Return the user's current role, active flag and token_version, or None."""
        ...

    async def bump_token_version(self, user_id: int) -> None:
        """Add 1 to token_version, which makes every token issued so far invalid."""
        ...

    async def list_users(
        self,
        role: Role | None,
        is_active: bool | None,
        search: str | None,
        limit: int,
        offset: int,
    ) -> tuple[list[ManagedUser], int]:
        """Return a stable page of matching users and the total matching count."""
        ...

    async def get_user(self, user_id: int) -> ManagedUser | None:
        """Return a managed user, or None."""
        ...

    async def create_user(
        self, full_name: str, email: str, password_hash: str, role: Role
    ) -> ManagedUser:
        """Create a user and return it without its password hash."""
        ...

    async def update_user(
        self,
        user_id: int,
        full_name: str,
        email: str,
        role: Role,
        is_active: bool,
    ) -> ManagedUser | None:
        """Update a user and bump token_version only when role or active status changes."""
        ...

    async def reset_password(self, user_id: int, password_hash: str) -> bool:
        """Replace a password, flag it as temporary and revoke existing tokens in one statement."""
        ...

    async def change_own_password(self, user_id: int, password_hash: str) -> bool:
        """Replace a password, clear the temporary flag and revoke old tokens in one statement."""
        ...


class CustomerRepository(Protocol):
    """Queries and writes for customers and their sites."""

    async def list_customers(
        self, search: str | None, limit: int, offset: int
    ) -> tuple[list[Customer], int]:
        """Return a stable page of customers and the total matching count."""
        ...

    async def get_customer(self, customer_id: int) -> Customer | None:
        """Return a customer and its sites, or None."""
        ...

    async def create_customer(
        self, name: str, contact_name: str, phone: str, email: str
    ) -> Customer:
        """Create a customer."""
        ...

    async def update_customer(
        self, customer_id: int, name: str, contact_name: str, phone: str, email: str
    ) -> Customer | None:
        """Update a customer."""
        ...

    async def delete_customer(self, customer_id: int) -> bool:
        """Delete a customer unless a site belonging to it has jobs."""
        ...


class SiteRepository(Protocol):
    """Queries and writes for sites."""

    async def list_sites(
        self, customer_id: int | None, search: str | None, limit: int, offset: int
    ) -> tuple[list[Site], int]:
        """Return a stable page of matching sites and the total matching count."""
        ...

    async def get_site(self, site_id: int, field_staff_id: int | None) -> Site | None:
        """Return a site, restricting FieldStaff to sites with their own jobs."""
        ...

    async def create_site(
        self, customer_id: int, name: str, address: str, latitude: float, longitude: float
    ) -> Site | None:
        """Create a site, or return None if its customer does not exist."""
        ...

    async def update_site(
        self,
        site_id: int,
        customer_id: int,
        name: str,
        address: str,
        latitude: float,
        longitude: float,
    ) -> Site | None:
        """Update a site, or return None if the site or customer does not exist."""
        ...

    async def delete_site(self, site_id: int) -> bool:
        """Delete a site unless jobs refer to it."""
        ...


class JobForStatus(BaseModel):
    """The few job fields the status rules need."""

    model_config = ConfigDict(frozen=True)

    id: int
    status: JobStatus
    assigned_to: int | None
    job_date: date


class JobHistoryRecord(BaseModel):
    """One immutable job-status transition and its actor."""

    model_config = ConfigDict(frozen=True)

    old_status: JobStatus | None
    new_status: JobStatus
    changed_by: str
    changed_at: datetime
    note: str | None


class ActionRequest(BaseModel):
    """A status action that was already done, remembered by its clientRequestId."""

    client_request_id: str
    user_id: int
    job_id: int
    action: JobAction
    result_status: JobStatus
    failure_reason: str | None = None


class JobSnapshot(BaseModel):
    """A job's current state and its last change, shown to someone whose edit lost a race."""

    model_config = ConfigDict(frozen=True)

    id: int
    status: JobStatus
    version: int
    assigned_to: int | None
    assigned_to_name: str | None
    last_changed_by: str | None
    last_changed_at: datetime | None
    last_note: str | None


class JobRepository(Protocol):
    """Queries and writes for job CRUD."""

    async def list_my_jobs(self, user_id: int, job_date: date) -> list[JobRecord]:
        """Return only this field worker's jobs for a date in schedule order."""
        ...

    async def list_jobs(
        self,
        from_date: date | None,
        to_date: date | None,
        status: JobStatus | None,
        assigned_to: int | None,
        unassigned: bool,
        limit: int,
        offset: int,
        overdue: bool = False,
    ) -> tuple[list[JobRecord], int]:
        """Return a stable page of jobs matching the planner filters."""
        ...

    async def get_schedule(
        self, from_date: date, to_date: date
    ) -> tuple[list[JobRecord], list[AssignableStaff]]:
        """Return matching jobs and all active field staff, including those without jobs."""
        ...

    async def get_job_detail(self, job_id: int) -> JobRecord | None:
        """Return a job with its site and customer details."""
        ...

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
        """Create a job, or return None if its site does not exist."""
        ...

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
        """Update an editable job only if its version and status are unchanged."""
        ...

    async def delete_created_job(self, job_id: int) -> bool:
        """Delete a job only while its status is Created."""
        ...


class JobStatusRepository(Protocol):
    """Queries behind the job status actions."""

    async def get_job(self, job_id: int) -> JobForStatus | None:
        """Return the job, or None if it does not exist."""
        ...

    async def get_history(self, job_id: int) -> list[JobHistoryRecord]:
        """Return the job's history from oldest to newest with actor names."""
        ...

    async def is_on_duty(self, user_id: int) -> bool:
        """True if the user has an open duty session."""
        ...

    async def has_report(self, job_id: int) -> bool:
        """True if a report was submitted for the job."""
        ...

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

        With a `client_request_id`, the request is remembered in the same transaction.
        Returns False, changing nothing, if the job is no longer in the `old` status or
        the id was just used by another request.
        """
        ...

    async def get_action_request(self, client_request_id: str) -> ActionRequest | None:
        """Return the action already done under this id, or None."""
        ...

    async def get_snapshot(self, job_id: int) -> JobSnapshot | None:
        """Return the job's current state and last history row, or None if it is gone."""
        ...

    async def get_assignable_staff(self, staff_id: int) -> AssignableStaff | None:
        """Return the user if they are an active FieldStaff, else None."""
        ...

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
        """Set the worker and status and write the history row in one transaction.

        Returns False, changing nothing, if the job is no longer in the `old` status or its
        version is not `expected_version`.
        """
        ...


class OpenDutySession(BaseModel):
    """A duty session that has not ended. `started_at` is UTC."""

    model_config = ConfigDict(frozen=True)

    id: int
    started_at: datetime


class DutyClosure(BaseModel):
    """The end time to give one open duty session. `ended_at` is UTC."""

    model_config = ConfigDict(frozen=True)

    session_id: int
    ended_at: datetime


class DutyAutoCloseRepository(Protocol):
    """Queries behind the duty auto-close job."""

    async def list_open_sessions(self) -> list[OpenDutySession]:
        """Return every session with no end time."""
        ...

    async def close_sessions(self, closures: list[DutyClosure]) -> int:
        """Set each session's end time if it is still open; return how many were closed."""
        ...


class PingRetentionRepository(Protocol):
    """Queries behind the ping retention job."""

    async def delete_pings_before(self, cutoff: datetime, limit: int) -> int:
        """Delete up to `limit` pings recorded before the UTC `cutoff`; return how many."""
        ...


class DashboardPeriod(BaseModel):
    """The business day the dashboard describes, worked out once by the service.

    `as_of` is the business-local moment "window end passed" is judged against (a naive
    datetime). `day_start_utc`/`day_end_utc` are the UTC bounds of the business day, because
    history timestamps are stored in UTC.
    """

    model_config = ConfigDict(frozen=True)

    day: date
    as_of: datetime
    day_start_utc: datetime
    day_end_utc: datetime


class DashboardCounts(BaseModel):
    """The four dashboard counters (docs/specification.md section 8)."""

    model_config = ConfigDict(frozen=True)

    completed_today: int
    in_progress: int
    overdue: int
    unassigned: int


class AttentionJob(BaseModel):
    """One overdue or unassigned job, with just the fields the dashboard shows."""

    model_config = ConfigDict(frozen=True)

    id: int
    title: str
    site_name: str
    job_date: date
    window_start: time
    window_end: time
    status: JobStatus
    priority: JobPriority
    assigned_to: JobAssignee | None
    reason: AttentionReason


class DashboardRepository(Protocol):
    """Read-only dashboard aggregates."""

    async def get_counts(self, period: DashboardPeriod) -> DashboardCounts:
        """Return the four counters from one aggregate query."""
        ...

    async def list_attention(
        self, period: DashboardPeriod, limit: int
    ) -> tuple[list[AttentionJob], int]:
        """Return at most `limit` overdue/unassigned jobs and how many there are in all."""
        ...


class DutyStatus(BaseModel):
    """Whether a user is on duty, and when the open session started (UTC)."""

    model_config = ConfigDict(frozen=True)

    on_duty: bool
    started_at: datetime | None


class DutyRepository(Protocol):
    """Queries and writes for duty sessions."""

    async def get_duty(self, user_id: int) -> DutyStatus:
        """Return the user's duty status."""
        ...

    async def start_duty(self, user_id: int) -> DutyStatus:
        """Open a session unless one is already open; return the open session."""
        ...

    async def end_duty(self, user_id: int) -> DutyStatus:
        """Close the user's open session, if any."""
        ...


class PositionUser(BaseModel):
    """The field worker a position belongs to."""

    model_config = ConfigDict(frozen=True)

    id: int
    full_name: str


class PositionJob(BaseModel):
    """The job a field worker has started."""

    model_config = ConfigDict(frozen=True)

    id: int
    title: str


class CurrentPosition(BaseModel):
    """The latest ping of an on-duty worker; recorded_at is a UTC time without a zone."""

    model_config = ConfigDict(frozen=True)

    user: PositionUser
    latitude: float
    longitude: float
    recorded_at: datetime
    current_job: PositionJob | None


class PingRecord(BaseModel):
    """One stored location ping; recorded_at is a UTC time without a zone."""

    model_config = ConfigDict(frozen=True)

    latitude: float
    longitude: float
    accuracy_m: float | None
    recorded_at: datetime


class LocationRepository(Protocol):
    """Queries and writes for location pings."""

    async def add_ping(
        self,
        user_id: int,
        latitude: float,
        longitude: float,
        accuracy_m: float | None,
        recorded_at: datetime,
    ) -> bool:
        """Store the ping if the user has an open duty session; False, storing nothing, if not.

        `recorded_at` is UTC without a zone.
        """
        ...

    async def list_current_positions(self) -> list[CurrentPosition]:
        """Return the latest ping of every on-duty worker, with the job they have started."""
        ...

    async def list_pings(
        self, user_id: int, from_utc: datetime, to_utc: datetime, limit: int, offset: int
    ) -> tuple[list[PingRecord], int] | None:
        """Return a newest-first page of the user's pings in the range and the total count.

        The range is inclusive and in UTC without a zone. Returns None if the user does not exist.
        """
        ...
