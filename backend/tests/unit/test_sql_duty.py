"""Starting duty locks the user first, so two taps cannot open two sessions."""

from datetime import datetime
from types import SimpleNamespace

from app.repositories.sql_duty import SqlDutyRepository

OPENED = datetime(2026, 12, 15, 4, 0, 0)


class RecordingConnection:
    """Stands in for AsyncConnection: records each statement, commit and rollback."""

    def __init__(self, open_session: datetime | None) -> None:
        self.log: list[str] = []
        self.open_session = open_session

    async def execute(self, statement, params=None):
        text = " ".join(str(statement).split())
        self.log.append(text.split(" WHERE")[0].split(" VALUES")[0].split(" SET")[0])
        if text.startswith("INSERT INTO duty_sessions"):
            self.open_session = OPENED
        return SimpleNamespace(
            scalar_one_or_none=lambda: self.open_session,
            scalar_one=lambda: self.open_session,
        )

    async def commit(self) -> None:
        self.log.append("COMMIT")

    async def rollback(self) -> None:
        self.log.append("ROLLBACK")


def repository(conn: RecordingConnection) -> SqlDutyRepository:
    return SqlDutyRepository(conn)  # type: ignore[arg-type]


async def test_start_locks_the_user_then_opens_one_session_in_one_transaction() -> None:
    conn = RecordingConnection(open_session=None)

    status = await repository(conn).start_duty(7)

    assert status.on_duty and status.started_at == OPENED
    assert conn.log == [
        "SELECT id FROM users",
        "SELECT started_at FROM duty_sessions",
        "INSERT INTO duty_sessions (user_id, started_at)",
        "SELECT started_at FROM duty_sessions",
        "COMMIT",
    ]


async def test_start_with_an_open_session_inserts_nothing() -> None:
    conn = RecordingConnection(open_session=OPENED)

    status = await repository(conn).start_duty(7)

    assert status.started_at == OPENED
    assert not any(line.startswith("INSERT") for line in conn.log)
    assert conn.log[-1] == "COMMIT"


async def test_end_closes_open_sessions_in_one_transaction() -> None:
    conn = RecordingConnection(open_session=OPENED)

    status = await repository(conn).end_duty(7)

    assert not status.on_duty and status.started_at is None
    assert conn.log == ["SELECT id FROM users", "UPDATE duty_sessions", "COMMIT"]
