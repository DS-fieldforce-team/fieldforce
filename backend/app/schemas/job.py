from datetime import UTC, datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from app.domain.enums import JobStatus
from app.repositories.base import JobSnapshot


class JobStatusOut(BaseModel):
    """What a status action returns: the job's new status."""

    model_config = ConfigDict(populate_by_name=True)

    id: int
    status: JobStatus
    failure_reason: str | None = Field(default=None, serialization_alias="failureReason")


class FailJobIn(BaseModel):
    """Body of POST /jobs/{id}/fail."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True, populate_by_name=True)

    reason: str = Field(min_length=5, max_length=500)
    # Every queued offline request carries one (spec section 9.2): a repeat gets the first answer.
    client_request_id: UUID | None = Field(default=None, alias="clientRequestId")


class StatusActionIn(BaseModel):
    """Optional body of POST /jobs/{id}/start and /complete."""

    model_config = ConfigDict(extra="forbid", populate_by_name=True)

    client_request_id: UUID | None = Field(default=None, alias="clientRequestId")


class AssignJobIn(BaseModel):
    """Body of POST /jobs/{id}/assign. `version` is the job version the planner was looking at."""

    model_config = ConfigDict(extra="forbid", populate_by_name=True)

    staff_id: int = Field(alias="staffId", ge=1)
    version: int = Field(ge=1)


class UnassignJobIn(BaseModel):
    """Body of POST /jobs/{id}/unassign."""

    model_config = ConfigDict(extra="forbid")

    version: int = Field(ge=1)


class StaffRef(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    id: int
    full_name: str = Field(serialization_alias="fullName")


class LastChange(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    changed_by: str | None = Field(serialization_alias="changedBy")
    changed_at: datetime = Field(serialization_alias="changedAt")
    note: str | None


class CurrentJobOut(BaseModel):
    """Sent inside a 409 CONCURRENT_MODIFICATION so the UI can say what changed."""

    model_config = ConfigDict(populate_by_name=True)

    id: int
    status: JobStatus
    version: int
    assigned_to: StaffRef | None = Field(serialization_alias="assignedTo")
    last_change: LastChange | None = Field(serialization_alias="lastChange")

    @classmethod
    def from_snapshot(cls, snapshot: JobSnapshot) -> "CurrentJobOut":
        assigned = None
        if snapshot.assigned_to is not None and snapshot.assigned_to_name is not None:
            assigned = StaffRef(id=snapshot.assigned_to, full_name=snapshot.assigned_to_name)
        last = None
        if snapshot.last_changed_at is not None:
            last = LastChange(
                changed_by=snapshot.last_changed_by,
                changed_at=snapshot.last_changed_at.replace(tzinfo=UTC),  # stored as UTC
                note=snapshot.last_note,
            )
        return cls(
            id=snapshot.id,
            status=snapshot.status,
            version=snapshot.version,
            assigned_to=assigned,
            last_change=last,
        )
