"""Deletes old location pings (specification §9.1, retention)."""

from collections.abc import Callable
from datetime import datetime, timedelta

from app.repositories.base import PingRetentionRepository
from app.services.duty_autoclose_service import utc_now


class PingRetentionService:
    """Deletes pings older than the retention period, a small batch at a time."""

    def __init__(
        self,
        pings: PingRetentionRepository,
        retention_days: int,
        batch_size: int,
        now: Callable[[], datetime] = utc_now,
    ) -> None:
        self.pings = pings
        self.retention_days = retention_days
        self.batch_size = batch_size
        self.now = now

    async def delete_old_pings(self) -> int:
        """Delete every ping older than the retention period; return how many."""
        cutoff = (self.now() - timedelta(days=self.retention_days)).replace(tzinfo=None)
        total = 0
        while True:
            deleted = await self.pings.delete_pings_before(cutoff, self.batch_size)
            total += deleted
            if deleted < self.batch_size:  # a short batch means nothing older is left
                return total
