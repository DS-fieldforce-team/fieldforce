"""Response model for the duty endpoints."""

from datetime import UTC, datetime

from pydantic import BaseModel, ConfigDict, Field

from app.repositories.base import DutyStatus


class DutyOut(BaseModel):
    """Whether the signed-in field worker is on duty, and since when."""

    model_config = ConfigDict(populate_by_name=True)

    on_duty: bool = Field(serialization_alias="onDuty")
    started_at: datetime | None = Field(serialization_alias="startedAt")


def duty_out(status: DutyStatus) -> DutyOut:
    """Convert the repository status to its public model, marking the stored UTC time as UTC."""
    started_at = None if status.started_at is None else status.started_at.replace(tzinfo=UTC)
    return DutyOut(on_duty=status.on_duty, started_at=started_at)
