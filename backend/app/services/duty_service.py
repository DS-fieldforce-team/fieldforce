"""Duty use cases."""

from app.repositories.base import CurrentUser, DutyRepository, DutyStatus


class DutyService:
    def __init__(self, duty: DutyRepository) -> None:
        self.duty = duty

    async def get_duty(self, user: CurrentUser) -> DutyStatus:
        """Return whether the user is on duty now."""
        return await self.duty.get_duty(user.id)

    async def start_duty(self, user: CurrentUser) -> DutyStatus:
        """Go on duty. Repeating it keeps the open session instead of opening another."""
        return await self.duty.start_duty(user.id)

    async def end_duty(self, user: CurrentUser) -> DutyStatus:
        """Go off duty. Repeating it changes nothing."""
        return await self.duty.end_duty(user.id)
