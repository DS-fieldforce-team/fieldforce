"""Request and response models for job CRUD endpoints."""

from datetime import date, time

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    field_serializer,
    field_validator,
    model_validator,
)

from app.domain.enums import JobPriority, JobStatus
from app.repositories.base import JobRecord


class JobIn(BaseModel):
    """Fields accepted when creating or updating a job."""

    model_config = ConfigDict(
        extra="forbid",
        populate_by_name=True,
        json_schema_extra={
            "examples": [
                {
                    "title": "Pump check",
                    "description": "Inspect the pump and record its condition.",
                    "siteId": 3,
                    "jobDate": "2026-12-17",
                    "windowStart": "09:00",
                    "windowEnd": "10:00",
                    "priority": "High",
                    "assignedTo": 7,
                }
            ]
        },
    )

    title: str = Field(min_length=1, max_length=160)
    description: str = Field(max_length=65535)
    site_id: int = Field(alias="siteId", ge=1)
    job_date: date = Field(alias="jobDate")
    window_start: time = Field(alias="windowStart")
    window_end: time = Field(alias="windowEnd")
    priority: JobPriority
    assigned_to: int | None = Field(default=None, alias="assignedTo", ge=1)

    @field_validator("title")
    @classmethod
    def normalize_title(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("title cannot be blank.")
        return value

    @field_validator("window_start", "window_end")
    @classmethod
    def validate_time_format(cls, value: time) -> time:
        if value.tzinfo is not None or value.second != 0 or value.microsecond != 0:
            raise ValueError("Times must use local HH:mm format.")
        return value

    @model_validator(mode="after")
    def validate_window(self) -> "JobIn":
        if self.window_end <= self.window_start:
            raise ValueError("windowEnd must be later than windowStart.")
        return self


class JobUpdateIn(JobIn):
    """Fields accepted when updating a job, including its optimistic-lock version."""

    model_config = ConfigDict(
        extra="forbid",
        populate_by_name=True,
        json_schema_extra={
            "examples": [
                {
                    "title": "Pump check",
                    "description": "Inspect the pump and record its condition.",
                    "siteId": 3,
                    "jobDate": "2026-12-17",
                    "windowStart": "09:00",
                    "windowEnd": "10:00",
                    "priority": "High",
                    "assignedTo": 7,
                    "version": 1,
                }
            ]
        },
    )
    version: int = Field(ge=1)


class JobCustomerOut(BaseModel):
    model_config = ConfigDict(populate_by_name=True, from_attributes=True)

    id: int
    name: str
    contact_name: str = Field(serialization_alias="contactName")
    phone: str


class JobSiteOut(BaseModel):
    model_config = ConfigDict(populate_by_name=True, from_attributes=True)

    id: int
    name: str
    address: str
    latitude: float
    longitude: float
    customer: JobCustomerOut


class JobAssigneeOut(BaseModel):
    model_config = ConfigDict(populate_by_name=True, from_attributes=True)

    id: int
    full_name: str = Field(serialization_alias="fullName")


class JobOut(BaseModel):
    """Job DTO returned by detail and write endpoints."""

    model_config = ConfigDict(populate_by_name=True, from_attributes=True)

    id: int
    title: str
    description: str
    site: JobSiteOut
    job_date: date = Field(serialization_alias="jobDate")
    window_start: time = Field(serialization_alias="windowStart")
    window_end: time = Field(serialization_alias="windowEnd")
    priority: JobPriority
    assigned_to: JobAssigneeOut | None = Field(serialization_alias="assignedTo")
    status: JobStatus
    failure_reason: str | None = Field(serialization_alias="failureReason")
    is_overdue: bool = Field(serialization_alias="isOverdue")
    version: int

    @field_serializer("window_start", "window_end")
    def serialize_time(self, value: time) -> str:
        return value.strftime("%H:%M")


def job_out(job: JobRecord) -> JobOut:
    """Convert repository job data to its public response model."""
    return JobOut.model_validate(job)
