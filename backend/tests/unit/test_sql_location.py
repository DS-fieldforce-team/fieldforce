"""Storing a ping checks the duty session in the same statement; reading positions is one query."""

from datetime import datetime
from types import SimpleNamespace

import pytest

from app.repositories.sql_location import (
    COUNT_PINGS,
    LIST_CURRENT_POSITIONS,
    LIST_PINGS,
    SqlLocationRepository,
)

RECORDED = datetime(2026, 12, 15, 4, 30, 0)


class RecordingConnection:
    """Stands in for AsyncConnection: records each statement, commit and rollback."""

    def __init__(self, rowcount: int = 1, rows: list[SimpleNamespace] | None = None) -> None:
        self.log: list[str] = []
        self.params: list[dict | None] = []
        self.rowcount = rowcount
        self.rows = rows or []
        self.fail = False
        self.scalar = 0

    async def execute(self, statement, params=None):
        if self.fail:
            raise RuntimeError("database is down")
        self.log.append(" ".join(str(statement).split()))
        self.params.append(params)
        return SimpleNamespace(
            rowcount=self.rowcount,
            all=lambda: self.rows,
            first=lambda: self.rows[0] if self.rows else None,
            scalar_one=lambda: self.scalar,
            mappings=lambda: self.rows,
        )

    async def commit(self) -> None:
        self.log.append("COMMIT")

    async def rollback(self) -> None:
        self.log.append("ROLLBACK")


def repository(conn: RecordingConnection) -> SqlLocationRepository:
    return SqlLocationRepository(conn)  # type: ignore[arg-type]


async def test_a_ping_is_inserted_from_the_open_duty_session_in_one_statement() -> None:
    conn = RecordingConnection(rowcount=1)

    stored = await repository(conn).add_ping(7, 24.86, 67.0, 5.0, RECORDED)

    assert stored is True
    assert len(conn.log) == 2
    assert conn.log[0].startswith("INSERT INTO location_pings")
    assert "FROM duty_sessions WHERE user_id = :user_id AND ended_at IS NULL" in conn.log[0]
    assert conn.log[1] == "COMMIT"
    assert conn.params[0] == {
        "user_id": 7,
        "latitude": 24.86,
        "longitude": 67.0,
        "accuracy_m": 5.0,
        "recorded_at": RECORDED,
    }


async def test_a_ping_from_a_user_off_duty_inserts_no_row() -> None:
    conn = RecordingConnection(rowcount=0)

    stored = await repository(conn).add_ping(7, 24.86, 67.0, None, RECORDED)

    assert stored is False


async def test_a_failed_insert_is_rolled_back() -> None:
    conn = RecordingConnection()
    conn.fail = True

    with pytest.raises(RuntimeError):
        await repository(conn).add_ping(7, 24.86, 67.0, None, RECORDED)

    assert conn.log == ["ROLLBACK"]


async def test_current_positions_are_read_with_one_query_and_nested_into_models() -> None:
    rows = [
        SimpleNamespace(
            user_id=3,
            full_name="Ayesha Khan",
            latitude=24.86,
            longitude=67.0,
            recorded_at=RECORDED,
            job_id=41,
            job_title="Fix the pump",
        ),
        SimpleNamespace(
            user_id=4,
            full_name="Bilal Ahmed",
            latitude=24.9,
            longitude=67.1,
            recorded_at=RECORDED,
            job_id=None,
            job_title=None,
        ),
    ]
    conn = RecordingConnection(rows=rows)

    positions = await repository(conn).list_current_positions()

    assert len(conn.log) == 1
    assert [p.user.id for p in positions] == [3, 4]
    assert positions[0].current_job is not None and positions[0].current_job.id == 41
    assert positions[1].current_job is None


def test_the_current_positions_query_uses_the_ping_index_and_only_on_duty_workers() -> None:
    sql = " ".join(str(LIST_CURRENT_POSITIONS).split())

    assert "SELECT *" not in sql and ".*" not in sql
    assert "ORDER BY latest.recorded_at DESC" in sql  # served by ix_pings_user_time
    assert "started.status = 'Started'" in sql
    assert "d.ended_at IS NULL" in sql
    # Only pings from the open duty session count, not an older session's last position.
    assert "latest.recorded_at >= (" in sql
    assert "open_session.ended_at IS NULL" in sql


async def test_a_ping_history_page_is_one_existence_check_one_count_and_one_page() -> None:
    from_utc, to_utc = datetime(2026, 12, 15), datetime(2026, 12, 16)
    conn = RecordingConnection(
        rows=[
            {
                "latitude": 24.86,
                "longitude": 67.0,
                "accuracy_m": None,
                "recorded_at": RECORDED,
            }
        ]
    )
    conn.scalar = 41

    history = await repository(conn).list_pings(3, from_utc, to_utc, 20, 40)

    assert history is not None
    pings, total_count = history
    assert total_count == 41
    assert [p.recorded_at for p in pings] == [RECORDED]
    assert pings[0].accuracy_m is None
    assert len(conn.log) == 3
    assert conn.params[1] == {"user_id": 3, "from_utc": from_utc, "to_utc": to_utc}
    assert conn.params[2] == {
        "user_id": 3,
        "from_utc": from_utc,
        "to_utc": to_utc,
        "limit": 20,
        "offset": 40,
    }


async def test_ping_history_of_a_user_that_does_not_exist_runs_no_further_query() -> None:
    conn = RecordingConnection(rows=[])

    history = await repository(conn).list_pings(999, datetime(2026, 12, 15), RECORDED, 20, 0)

    assert history is None
    assert len(conn.log) == 1


def test_the_ping_history_queries_use_the_ping_index_and_a_stable_newest_first_order() -> None:
    page = " ".join(str(LIST_PINGS).split())
    count = " ".join(str(COUNT_PINGS).split())

    assert "SELECT *" not in page and ".*" not in page
    assert "WHERE user_id = :user_id AND recorded_at BETWEEN :from_utc AND :to_utc" in page
    assert "ORDER BY recorded_at DESC, id DESC LIMIT :limit OFFSET :offset" in page
    assert "WHERE user_id = :user_id AND recorded_at BETWEEN :from_utc AND :to_utc" in count
