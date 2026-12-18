from datetime import datetime
from types import SimpleNamespace
from typing import Any

import pytest

from app.repositories.base import DutyClosure
from app.repositories.sql_maintenance import (
    CLOSE_SESSION,
    DELETE_OLD_PINGS,
    LIST_OPEN_SESSIONS,
    SqlDutyAutoCloseRepository,
    SqlPingRetentionRepository,
)


class RecordingConnection:
    def __init__(self, rows: list[dict[str, Any]] | None = None, rowcount: int = 0) -> None:
        self.rows = rows or []
        self.rowcount = rowcount
        self.executed: list[tuple[Any, Any]] = []
        self.commits = 0
        self.rollbacks = 0
        self.fail = False

    async def execute(self, statement: Any, params: Any = None) -> Any:
        self.executed.append((statement, params))
        if self.fail:
            raise RuntimeError("database down")
        return SimpleNamespace(mappings=lambda: self.rows, rowcount=self.rowcount)

    async def commit(self) -> None:
        self.commits += 1

    async def rollback(self) -> None:
        self.rollbacks += 1


async def test_open_sessions_query_returns_sessions_with_no_end_time() -> None:
    conn = RecordingConnection(rows=[{"id": 3, "started_at": datetime(2026, 12, 18, 1, 0)}])

    sessions = await SqlDutyAutoCloseRepository(conn).list_open_sessions()  # type: ignore[arg-type]

    assert conn.executed[0][0] is LIST_OPEN_SESSIONS
    assert "ended_at IS NULL" in str(LIST_OPEN_SESSIONS)
    assert [(s.id, s.started_at) for s in sessions] == [(3, datetime(2026, 12, 18, 1, 0))]


async def test_closing_sets_ended_at_only_on_sessions_that_are_still_open() -> None:
    conn = RecordingConnection(rowcount=2)
    closures = [
        DutyClosure(session_id=1, ended_at=datetime(2026, 12, 18, 12, 0)),
        DutyClosure(session_id=2, ended_at=datetime(2026, 12, 18, 19, 0)),
    ]

    closed = await SqlDutyAutoCloseRepository(conn).close_sessions(closures)  # type: ignore[arg-type]

    assert closed == 2
    assert conn.executed[0][0] is CLOSE_SESSION
    assert conn.executed[0][1] == [
        {"session_id": 1, "ended_at": datetime(2026, 12, 18, 12, 0)},
        {"session_id": 2, "ended_at": datetime(2026, 12, 18, 19, 0)},
    ]
    assert "AND ended_at IS NULL" in str(CLOSE_SESSION)
    assert conn.commits == 1


async def test_closing_nothing_runs_no_statement() -> None:
    conn = RecordingConnection()

    assert await SqlDutyAutoCloseRepository(conn).close_sessions([]) == 0  # type: ignore[arg-type]
    assert conn.executed == []


def test_the_close_statement_never_deletes_a_session() -> None:
    assert "DELETE" not in str(CLOSE_SESSION).upper()


async def test_ping_delete_is_limited_and_committed_per_batch() -> None:
    conn = RecordingConnection(rowcount=100)
    cutoff = datetime(2026, 11, 18, 12, 0)

    deleted = await SqlPingRetentionRepository(conn).delete_pings_before(cutoff, 100)  # type: ignore[arg-type]

    assert deleted == 100
    assert conn.executed == [(DELETE_OLD_PINGS, {"cutoff": cutoff, "limit": 100})]
    assert "recorded_at < :cutoff" in str(DELETE_OLD_PINGS)
    assert "LIMIT :limit" in str(DELETE_OLD_PINGS)
    assert conn.commits == 1


async def test_a_failed_ping_delete_is_rolled_back_and_raised() -> None:
    conn = RecordingConnection()
    conn.fail = True

    with pytest.raises(RuntimeError):
        await SqlPingRetentionRepository(conn).delete_pings_before(datetime(2026, 1, 1), 10)  # type: ignore[arg-type]

    assert conn.rollbacks == 1
    assert conn.commits == 0
