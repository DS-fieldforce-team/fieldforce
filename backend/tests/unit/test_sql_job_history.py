from datetime import datetime
from types import SimpleNamespace

from app.domain.enums import JobStatus
from app.repositories.sql_job_status import GET_JOB_HISTORY, SqlJobStatusRepository


class HistoryConnection:
    def __init__(self) -> None:
        self.statement = None
        self.params = None

    async def execute(self, statement, params):
        self.statement = statement
        self.params = params
        rows = [
            {
                "old_status": None,
                "new_status": "Created",
                "changed_by": "Sana Planner",
                "changed_at": datetime(2026, 12, 16, 8, 0),
                "note": "Job created",
            },
            {
                "old_status": "Created",
                "new_status": "Assigned",
                "changed_by": "Sana Planner",
                "changed_at": datetime(2026, 12, 16, 8, 5),
                "note": "Assigned to Usman Worker",
            },
        ]
        return SimpleNamespace(mappings=lambda: rows)


async def test_history_query_returns_named_actors_in_insertion_order() -> None:
    connection = HistoryConnection()
    repository = SqlJobStatusRepository(connection)  # type: ignore[arg-type]

    records = await repository.get_history(42)

    assert connection.statement is GET_JOB_HISTORY
    assert connection.params == {"job_id": 42}
    assert "JOIN users u ON u.id = h.changed_by" in str(GET_JOB_HISTORY)
    assert "ORDER BY h.id" in str(GET_JOB_HISTORY)
    assert [record.new_status for record in records] == [
        JobStatus.CREATED,
        JobStatus.ASSIGNED,
    ]
    assert [record.changed_by for record in records] == ["Sana Planner", "Sana Planner"]
