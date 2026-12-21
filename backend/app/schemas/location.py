"""Request and response models for the location endpoints."""

from datetime import UTC, datetime

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field

from app.repositories.base import CurrentPosition, PingRecord

# DECIMAL(8,2) in location_pings.accuracy_m.
MAX_ACCURACY_M = 999_999.99


class LocationIn(BaseModel):
    """Body of POST /locations: one position reading from the worker's device."""

    model_config = ConfigDict(
        extra="forbid",
        populate_by_name=True,
        json_schema_extra={
            "examples": [
                {
                    "latitude": 24.8607,
                    "longitude": 67.0011,
                    "accuracy": 12.5,
                    "recordedAt": "2026-12-15T04:30:00Z",
                }
            ]
        },
    )

    latitude: float = Field(ge=-90, le=90)
    longitude: float = Field(ge=-180, le=180)
    accuracy: float | None = Field(default=None, ge=0, le=MAX_ACCURACY_M)
    recorded_at: AwareDatetime = Field(alias="recordedAt")

    def recorded_at_utc(self) -> datetime:
        """The reading time as UTC without a zone, the way the database stores it."""
        return self.recorded_at.astimezone(UTC).replace(tzinfo=None)


class LocationAcceptedOut(BaseModel):
    """Answer to POST /locations: the ping was stored."""

    accepted: bool = True


class PositionUserOut(BaseModel):
    id: int
    full_name: str = Field(serialization_alias="fullName")


class PositionJobOut(BaseModel):
    id: int
    title: str


class CurrentPositionOut(BaseModel):
    """The latest position of one on-duty worker."""

    model_config = ConfigDict(populate_by_name=True)

    user: PositionUserOut
    latitude: float
    longitude: float
    recorded_at: datetime = Field(serialization_alias="recordedAt")
    current_job: PositionJobOut | None = Field(
        default=None,
        serialization_alias="currentJob",
        description="The worker's job in Started status. Left out when there is none.",
    )


def current_position_out(position: CurrentPosition) -> CurrentPositionOut:
    """Convert a repository position to its public model, marking the stored UTC time as UTC."""
    job = position.current_job
    return CurrentPositionOut(
        user=PositionUserOut(id=position.user.id, full_name=position.user.full_name),
        latitude=position.latitude,
        longitude=position.longitude,
        recorded_at=position.recorded_at.replace(tzinfo=UTC),
        current_job=None if job is None else PositionJobOut(id=job.id, title=job.title),
    )


class PingOut(BaseModel):
    """One stored ping."""

    latitude: float
    longitude: float
    accuracy: float | None = Field(description="Metres, or null when the device gave none.")
    recorded_at: datetime = Field(serialization_alias="recordedAt")


class PingHistoryOut(BaseModel):
    """A newest-first page of one worker's pings."""

    model_config = ConfigDict(populate_by_name=True)

    items: list[PingOut]
    page: int
    page_size: int = Field(serialization_alias="pageSize")
    total_count: int = Field(serialization_alias="totalCount")


def ping_history_out(
    pings: list[PingRecord], page: int, page_size: int, total_count: int
) -> PingHistoryOut:
    """Convert repository pings to a page, marking the stored UTC times as UTC."""
    return PingHistoryOut(
        items=[
            PingOut(
                latitude=p.latitude,
                longitude=p.longitude,
                accuracy=p.accuracy_m,
                recorded_at=p.recorded_at.replace(tzinfo=UTC),
            )
            for p in pings
        ],
        page=page,
        page_size=page_size,
        total_count=total_count,
    )
