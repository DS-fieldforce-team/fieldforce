"""Location use cases."""

import logging
from datetime import datetime, timedelta

from app.domain.exceptions import NotFoundError, NotOnDutyError, ValidationFailedError
from app.repositories.base import CurrentPosition, CurrentUser, LocationRepository, PingRecord

logger = logging.getLogger(__name__)

MAX_HISTORY_SPAN = timedelta(days=31)


class LocationService:
    def __init__(self, locations: LocationRepository) -> None:
        self.locations = locations

    async def record_location(
        self,
        user: CurrentUser,
        latitude: float,
        longitude: float,
        accuracy_m: float | None,
        recorded_at: datetime,
    ) -> None:
        """Store a ping, but only while the user is on duty (privacy rule, specification §9.1)."""
        stored = await self.locations.add_ping(
            user.id, latitude, longitude, accuracy_m, recorded_at
        )
        if not stored:
            raise NotOnDutyError("Start your duty before sharing your location.")

    async def current_positions(self) -> list[CurrentPosition]:
        """Return where every on-duty worker last was."""
        return await self.locations.list_current_positions()

    async def ping_history(
        self,
        admin: CurrentUser,
        user_id: int,
        from_utc: datetime,
        to_utc: datetime,
        page: int,
        page_size: int,
    ) -> tuple[list[PingRecord], int]:
        """Return one page of a user's pings, newest first. Every read is logged (§9.1).

        `from_utc` and `to_utc` are UTC without a zone. The log line names who looked at whose
        data, never the coordinates.
        """
        self._validate_history_range(from_utc, to_utc)
        history = await self.locations.list_pings(
            user_id, from_utc, to_utc, page_size, (page - 1) * page_size
        )
        if history is None:
            raise NotFoundError("User not found.")
        logger.info("Admin %d read the location history of user %d", admin.id, user_id)
        return history

    @staticmethod
    def _validate_history_range(from_utc: datetime, to_utc: datetime) -> None:
        if to_utc < from_utc:
            message = "to must not be before from."
            raise ValidationFailedError(message, errors={"from": [message], "to": [message]})
        if to_utc - from_utc > MAX_HISTORY_SPAN:
            message = f"The range can be at most {MAX_HISTORY_SPAN.days} days."
            raise ValidationFailedError(message, errors={"from": [message], "to": [message]})
