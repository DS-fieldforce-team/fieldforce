"""Hand-written SQL repository for location pings."""

from datetime import datetime

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncConnection

from app.repositories.base import CurrentPosition, PingRecord, PositionJob, PositionUser

# One statement checks the duty session and stores the ping, so going off duty between the check
# and the insert cannot leave a ping behind. No rows inserted means the user is off duty.
ADD_PING = text("""
    INSERT INTO location_pings (user_id, latitude, longitude, accuracy_m, recorded_at)
    SELECT :user_id, :latitude, :longitude, :accuracy_m, :recorded_at
    FROM duty_sessions
    WHERE user_id = :user_id AND ended_at IS NULL
    LIMIT 1
""")

# Both correlated lookups are LIMIT 1 on an index, so each on-duty worker costs two index probes:
# ix_pings_user_time for the newest ping and ix_jobs_status / the assigned_to key for the job.
# Only a ping from the current duty session counts, so a worker who has just gone on duty is not
# shown at yesterday's position. A ping may be stamped up to a minute before the session row
# because recorded_at is the phone's clock (a cached fix, or a few seconds of clock drift).
LIST_CURRENT_POSITIONS = text("""
    SELECT
        u.id AS user_id,
        u.full_name,
        p.latitude,
        p.longitude,
        p.recorded_at,
        j.id AS job_id,
        j.title AS job_title
    FROM users u
    JOIN location_pings p ON p.id = (
        SELECT latest.id
        FROM location_pings latest
        WHERE latest.user_id = u.id
          AND latest.recorded_at >= (
              SELECT DATE_SUB(MAX(open_session.started_at), INTERVAL 1 MINUTE)
              FROM duty_sessions open_session
              WHERE open_session.user_id = u.id AND open_session.ended_at IS NULL
          )
        ORDER BY latest.recorded_at DESC, latest.id DESC
        LIMIT 1
    )
    LEFT JOIN jobs j ON j.id = (
        SELECT started.id
        FROM jobs started
        WHERE started.assigned_to = u.id AND started.status = 'Started'
        ORDER BY started.id DESC
        LIMIT 1
    )
    WHERE u.is_active
      AND EXISTS (
          SELECT 1
          FROM duty_sessions d
          WHERE d.user_id = u.id AND d.ended_at IS NULL
      )
    ORDER BY u.full_name, u.id
""")

USER_EXISTS = text("""
    SELECT 1
    FROM users
    WHERE id = :user_id
""")

# Both history queries filter on user_id and a recorded_at range, so ix_pings_user_time serves them.
# InnoDB adds the primary key (id) to every secondary index, so the ORDER BY needs no sort.
COUNT_PINGS = text("""
    SELECT COUNT(*)
    FROM location_pings
    WHERE user_id = :user_id AND recorded_at BETWEEN :from_utc AND :to_utc
""")

LIST_PINGS = text("""
    SELECT latitude, longitude, accuracy_m, recorded_at
    FROM location_pings
    WHERE user_id = :user_id AND recorded_at BETWEEN :from_utc AND :to_utc
    ORDER BY recorded_at DESC, id DESC
    LIMIT :limit OFFSET :offset
""")


class SqlLocationRepository:
    """LocationRepository backed by MySQL."""

    def __init__(self, conn: AsyncConnection) -> None:
        self.conn = conn

    async def add_ping(
        self,
        user_id: int,
        latitude: float,
        longitude: float,
        accuracy_m: float | None,
        recorded_at: datetime,
    ) -> bool:
        """Store the ping unless the user is off duty; return whether it was stored."""
        params = {
            "user_id": user_id,
            "latitude": latitude,
            "longitude": longitude,
            "accuracy_m": accuracy_m,
            "recorded_at": recorded_at,
        }
        try:
            result = await self.conn.execute(ADD_PING, params)
            await self.conn.commit()
        except Exception:
            await self.conn.rollback()
            raise
        return result.rowcount == 1

    async def list_current_positions(self) -> list[CurrentPosition]:
        """Return the latest ping of every on-duty worker in one query."""
        result = await self.conn.execute(LIST_CURRENT_POSITIONS)
        return [
            CurrentPosition(
                user=PositionUser(id=row.user_id, full_name=row.full_name),
                latitude=row.latitude,
                longitude=row.longitude,
                recorded_at=row.recorded_at,
                current_job=(
                    None if row.job_id is None else PositionJob(id=row.job_id, title=row.job_title)
                ),
            )
            for row in result.all()
        ]

    async def list_pings(
        self, user_id: int, from_utc: datetime, to_utc: datetime, limit: int, offset: int
    ) -> tuple[list[PingRecord], int] | None:
        """Return a newest-first page of the user's pings in the range and the total count."""
        found = await self.conn.execute(USER_EXISTS, {"user_id": user_id})
        if found.first() is None:
            return None
        window = {"user_id": user_id, "from_utc": from_utc, "to_utc": to_utc}
        total_count = int((await self.conn.execute(COUNT_PINGS, window)).scalar_one())
        result = await self.conn.execute(LIST_PINGS, {**window, "limit": limit, "offset": offset})
        pings = [PingRecord.model_validate(dict(row)) for row in result.mappings()]
        return pings, total_count
