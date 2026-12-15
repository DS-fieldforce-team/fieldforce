"""The remembered request is written in the same transaction as the status change."""

from types import SimpleNamespace

import pytest
from sqlalchemy.exc import IntegrityError

from app.domain.enums import JobAction, JobStatus
from app.repositories.sql_job_status import SqlJobStatusRepository

RID = "6f1c2d3e-0000-4000-8000-000000000001"


class RecordingConnection:
    """Stands in for AsyncConnection: records each statement, commit and rollback."""

    def __init__(self, update_rows: int = 1, duplicate_request: bool = False) -> None:
        self.log: list[str] = []
        self.params: list[dict] = []
        self.update_rows = update_rows
        self.duplicate_request = duplicate_request

    async def execute(self, statement, params=None):
        text = " ".join(str(statement).split())
        self.log.append(text.split(" (")[0].split(" SET")[0])
        self.params.append(dict(params or {}))
        if text.startswith("INSERT INTO job_action_requests") and self.duplicate_request:
            raise IntegrityError("insert", {}, Exception("duplicate"))
        return SimpleNamespace(rowcount=self.update_rows)

    async def commit(self) -> None:
        self.log.append("COMMIT")

    async def rollback(self) -> None:
        self.log.append("ROLLBACK")


async def change(conn: RecordingConnection, request_id: str | None = RID) -> bool:
    repo = SqlJobStatusRepository(conn)  # type: ignore[arg-type]
    return await repo.change_status(
        1, JobStatus.ASSIGNED, JobStatus.STARTED, 7, None, JobAction.START, request_id
    )


async def test_the_request_is_saved_between_the_history_row_and_one_commit():
    conn = RecordingConnection()
    assert await change(conn) is True
    assert conn.log == [
        "UPDATE jobs",
        "INSERT INTO job_status_history",
        "INSERT INTO job_action_requests",
        "COMMIT",
    ]
    saved = conn.params[2]
    assert saved["client_request_id"] == RID
    assert (saved["user_id"], saved["job_id"], saved["action"]) == (7, 1, "start")
    assert saved["result_status"] == "Started"


async def test_without_an_id_nothing_is_remembered():
    conn = RecordingConnection()
    assert await change(conn, request_id=None) is True
    assert "INSERT INTO job_action_requests" not in conn.log


async def test_a_refused_update_writes_no_history_and_no_request():
    conn = RecordingConnection(update_rows=0)
    assert await change(conn) is False
    assert conn.log == ["UPDATE jobs", "ROLLBACK"]


async def test_an_id_used_a_moment_ago_rolls_everything_back_and_reports_no_change():
    conn = RecordingConnection(duplicate_request=True)
    assert await change(conn) is False
    assert conn.log[-1] == "ROLLBACK"
    assert "COMMIT" not in conn.log


async def test_other_database_errors_are_not_hidden():
    class Broken(RecordingConnection):
        async def execute(self, statement, params=None):
            if "job_status_history" in str(statement):
                raise IntegrityError("insert", {}, Exception("fk"))
            return await super().execute(statement, params)

    conn = Broken()
    with pytest.raises(IntegrityError):
        await change(conn)
    assert conn.log[-1] == "ROLLBACK"
