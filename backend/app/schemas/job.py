from pydantic import BaseModel, ConfigDict, Field

from app.domain.enums import JobStatus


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
    # Every queued offline request carries one (spec section 9.2). Only reports use it to
    # drop duplicates; for status actions a repeat is already refused by the state machine.
    client_request_id: str | None = Field(default=None, alias="clientRequestId", max_length=36)
