from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import text

from app.db.engine import get_engine
from app.repositories.sql_location import SqlLocationRepository

pytestmark = [
    pytest.mark.integration,
    pytest.mark.asyncio(loop_scope="session"),
]

FIELD_EMAIL = "usman@fieldforce.test"


async def test_current_position_ignores_pings_from_before_this_duty_session(
    mysql_database: str,
) -> None:
    """A worker who has just gone on duty is not shown at an older session's last position."""
    now = datetime.now(UTC).replace(tzinfo=None)
    async with get_engine().connect() as connection:
        worker_id = await connection.scalar(
            text("SELECT id FROM users WHERE email = :email"), {"email": FIELD_EMAIL}
        )
        assert worker_id is not None
        session = await connection.execute(
            text(
                "INSERT INTO duty_sessions (user_id, started_at) VALUES (:user_id, UTC_TIMESTAMP())"
            ),
            {"user_id": worker_id},
        )
        session_id = session.lastrowid
        await connection.commit()
        try:
            repository = SqlLocationRepository(connection)

            async def my_position() -> tuple[float, float] | None:
                rows = await repository.list_current_positions()
                mine = [row for row in rows if row.user.id == worker_id]
                return (mine[0].latitude, mine[0].longitude) if mine else None

            # The only ping is from yesterday's shift: on duty, but no position to show yet.
            assert await repository.add_ping(worker_id, 11.0, 11.0, None, now - timedelta(days=1))
            assert await my_position() is None

            # A ping from this session appears, and it wins over the older one.
            assert await repository.add_ping(worker_id, 22.0, 22.0, None, now)
            assert await my_position() == (22.0, 22.0)

            # A ping stamped a few seconds before the session row (phone clock) still counts.
            await connection.execute(
                text("DELETE FROM location_pings WHERE user_id = :user_id AND latitude = 22"),
                {"user_id": worker_id},
            )
            await connection.commit()
            assert await repository.add_ping(
                worker_id, 33.0, 33.0, None, now - timedelta(seconds=20)
            )
            assert await my_position() == (33.0, 33.0)
        finally:
            await connection.execute(
                text(
                    "DELETE FROM location_pings"
                    " WHERE user_id = :user_id AND latitude IN (11, 22, 33)"
                ),
                {"user_id": worker_id},
            )
            await connection.execute(
                text("DELETE FROM duty_sessions WHERE id = :session_id"),
                {"session_id": session_id},
            )
            await connection.commit()
