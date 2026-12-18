"""Response models for the dashboard endpoints."""

from datetime import date, time

from pydantic import BaseModel, ConfigDict, Field, field_serializer

from app.domain.enums import AttentionReason, JobPriority, JobStatus
from app.repositories.base import AttentionJob, DashboardCounts
from app.schemas.job_crud import JobAssigneeOut


class DashboardSummaryOut(BaseModel):
    """The four counters (docs/specification.md section 8)."""

    model_config = ConfigDict(populate_by_name=True, from_attributes=True)

    completed_today: int = Field(serialization_alias="completedToday")
    in_progress: int = Field(serialization_alias="inProgress")
    overdue: int
    unassigned: int


class AttentionJobOut(BaseModel):
    """One overdue or unassigned job, with the fields the dashboard list shows."""

    model_config = ConfigDict(populate_by_name=True, from_attributes=True)

    id: int
    title: str
    site_name: str = Field(serialization_alias="siteName")
    job_date: date = Field(serialization_alias="jobDate")
    window_start: time = Field(serialization_alias="windowStart")
    window_end: time = Field(serialization_alias="windowEnd")
    status: JobStatus
    priority: JobPriority
    assigned_to: JobAssigneeOut | None = Field(serialization_alias="assignedTo")
    reason: AttentionReason

    @field_serializer("window_start", "window_end")
    def serialize_time(self, value: time) -> str:
        return value.strftime("%H:%M")


class AttentionListOut(BaseModel):
    """The first jobs that need attention and how many there are in all."""

    model_config = ConfigDict(populate_by_name=True)

    items: list[AttentionJobOut]
    total_count: int = Field(serialization_alias="totalCount")


def summary_out(counts: DashboardCounts) -> DashboardSummaryOut:
    """Convert the repository counters to the public response."""
    return DashboardSummaryOut.model_validate(counts)


def attention_out(jobs: list[AttentionJob], total_count: int) -> AttentionListOut:
    """Convert repository jobs to the public attention list."""
    return AttentionListOut(
        items=[AttentionJobOut.model_validate(job) for job in jobs], total_count=total_count
    )
