"""Hand-written SQL for the background privacy jobs: duty auto-close and ping retention."""

from datetime import datetime

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncConnection

from app.repositories.base import DutyClosure, OpenDutySession

# Open sessions are at most one per person on duty, so this is a small result.
LIST_OPEN_SESSIONS = text("""
    SELECT id, started_at
    FROM duty_sessions
    WHERE ended_at IS NULL
    ORDER BY id
""")

# The ended_at IS NULL guard stops this overwriting a session the worker ended meanwhile.
CLOSE_SESSION = text("""
    UPDATE duty_sessions
    SET ended_at = :ended_at
    WHERE id = :session_id AND ended_at IS NULL
""")

# LIMIT keeps each delete short, so it never holds locks on the table for long.
# Uses ix_pings_recorded_at (migration 0005).
DELETE_OLD_PINGS = text("""
    DELETE FROM location_pings
    WHERE recorded_at < :cutoff
    LIMIT :limit
""")


class SqlDutyAutoCloseRepository:
    """DutyAutoCloseRepository backed by MySQL."""

    def __init__(self, conn: AsyncConnection) -> None:
        self.conn = conn

    async def list_open_sessions(self) -> list[OpenDutySession]:
        """Return every session with no end time."""
        result = await self.conn.execute(LIST_OPEN_SESSIONS)
        sessions = [OpenDutySession.model_validate(dict(row)) for row in result.mappings()]
        await self.conn.rollback()  # end the read-only transaction
        return sessions

    async def close_sessions(self, closures: list[DutyClosure]) -> int:
        """Set each session's end time if it is still open; return how many were closed."""
        if not closures:
            return 0
        params = [{"session_id": c.session_id, "ended_at": c.ended_at} for c in closures]
        try:
            result = await self.conn.execute(CLOSE_SESSION, params)
            await self.conn.commit()
        except Exception:
            await self.conn.rollback()
            raise
        return int(result.rowcount)


class SqlPingRetentionRepository:
    """PingRetentionRepository backed by MySQL."""

    def __init__(self, conn: AsyncConnection) -> None:
        self.conn = conn

    async def delete_pings_before(self, cutoff: datetime, limit: int) -> int:
        """Delete up to `limit` pings recorded before the UTC `cutoff`; return how many."""
        try:
            result = await self.conn.execute(DELETE_OLD_PINGS, {"cutoff": cutoff, "limit": limit})
            await self.conn.commit()  # one batch per transaction
        except Exception:
            await self.conn.rollback()
            raise
        return int(result.rowcount)
