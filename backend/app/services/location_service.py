"""Location use cases."""

from datetime import datetime

from app.domain.exceptions import NotOnDutyError
from app.repositories.base import CurrentPosition, CurrentUser, LocationRepository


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
