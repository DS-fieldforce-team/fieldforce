"""Hand-written SQL repository for duty sessions."""

from datetime import datetime

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncConnection

from app.repositories.base import DutyStatus

# Serialises one user's start/end requests, so a double tap cannot open two sessions.
LOCK_USER = text("""
    SELECT id
    FROM users
    WHERE id = :user_id
    FOR UPDATE
""")

GET_OPEN_SESSION = text("""
    SELECT started_at
    FROM duty_sessions
    WHERE user_id = :user_id AND ended_at IS NULL
    ORDER BY id DESC
    LIMIT 1
""")

# A locking read always sees the latest committed rows. A plain read could still use the
# snapshot taken by an earlier query of this request and miss a session opened a moment ago.
GET_OPEN_SESSION_FOR_UPDATE = text("""
    SELECT started_at
    FROM duty_sessions
    WHERE user_id = :user_id AND ended_at IS NULL
    ORDER BY id DESC
    LIMIT 1
    FOR UPDATE
""")

OPEN_SESSION = text("""
    INSERT INTO duty_sessions (user_id, started_at)
    VALUES (:user_id, UTC_TIMESTAMP())
""")

CLOSE_SESSIONS = text("""
    UPDATE duty_sessions
    SET ended_at = UTC_TIMESTAMP()
    WHERE user_id = :user_id AND ended_at IS NULL
""")


class SqlDutyRepository:
    """DutyRepository backed by MySQL."""

    def __init__(self, conn: AsyncConnection) -> None:
        self.conn = conn

    async def get_duty(self, user_id: int) -> DutyStatus:
        """Return whether the user has an open duty session, and when it started."""
        result = await self.conn.execute(GET_OPEN_SESSION, {"user_id": user_id})
        return _status(result.scalar_one_or_none())

    async def start_duty(self, user_id: int) -> DutyStatus:
        """Open a duty session unless one is already open, and return the open one."""
        params = {"user_id": user_id}
        try:
            await self.conn.execute(LOCK_USER, params)
            result = await self.conn.execute(GET_OPEN_SESSION_FOR_UPDATE, params)
            started_at = result.scalar_one_or_none()
            if started_at is None:
                await self.conn.execute(OPEN_SESSION, params)
                result = await self.conn.execute(GET_OPEN_SESSION, params)
                started_at = result.scalar_one()
            await self.conn.commit()
        except Exception:
            await self.conn.rollback()
            raise
        return _status(started_at)

    async def end_duty(self, user_id: int) -> DutyStatus:
        """Close the user's open duty session, if any."""
        try:
            await self.conn.execute(LOCK_USER, {"user_id": user_id})
            await self.conn.execute(CLOSE_SESSIONS, {"user_id": user_id})
            await self.conn.commit()
        except Exception:
            await self.conn.rollback()
            raise
        return _status(None)


def _status(started_at: datetime | None) -> DutyStatus:
    """Build the status from the open session's start time, or None when off duty."""
    return DutyStatus(on_duty=started_at is not None, started_at=started_at)
