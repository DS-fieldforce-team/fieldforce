from datetime import datetime

import pytest
from httpx import ASGITransport, AsyncClient

from app.api.deps import get_current_user, get_job_service
from app.domain.enums import JobStatus
from app.main import create_app
from app.repositories.base import CurrentUser, JobSnapshot
from app.services.job_service import JobService
from tests.fakes import PLANNER, TODAY, WORKER, FakeJobStatusRepository


async def post(path: str, user: CurrentUser, repo: FakeJobStatusRepository, **json):
    app = create_app()
    app.dependency_overrides[get_current_user] = lambda: user
    app.dependency_overrides[get_job_service] = lambda: JobService(repo, today=lambda: TODAY)
    async with AsyncClient(transport=ASGITransport(app), base_url="http://test") as client:
        return await client.post(f"/api/jobs/{path}", json=json or None)


def repo_with(status: JobStatus, assigned_to: int = WORKER.id) -> FakeJobStatusRepository:
    repo = FakeJobStatusRepository()
    repo.add_job(status, assigned_to=assigned_to)
    return repo


@pytest.mark.parametrize("action", ["start", "complete", "fail"])
async def test_planner_cannot_use_field_actions(action):
    """Z2: wrong role is refused and nothing changes."""
    repo = repo_with(JobStatus.STARTED)
    response = await post(f"1/{action}", PLANNER, repo, reason="Gate was locked")
    assert response.status_code == 403
    assert response.json()["code"] == "FORBIDDEN"
    assert repo.changes == []


@pytest.mark.parametrize("action", ["start", "complete", "fail"])
async def test_z5_worker_cannot_change_someone_elses_job(action: str) -> None:
    """Z5: another worker's job is refused with 403 and nothing changes."""
    repo = repo_with(JobStatus.ASSIGNED if action == "start" else JobStatus.STARTED, assigned_to=99)
    body = {"reason": "Site closed"} if action == "fail" else {}
    response = await post(f"1/{action}", WORKER, repo, **body)
    assert response.status_code == 403
    assert response.json()["detail"] == "This job is assigned to someone else."
    assert repo.changes == []


async def test_start_returns_the_new_status_in_contract_shape():
    response = await post("1/start", WORKER, repo_with(JobStatus.ASSIGNED))
    assert response.status_code == 200
    assert response.json() == {"id": 1, "status": "Started", "failureReason": None}


async def test_completed_job_cannot_be_started_returns_409():
    response = await post("1/start", WORKER, repo_with(JobStatus.COMPLETED))
    assert response.status_code == 409
    assert response.json()["code"] == "INVALID_TRANSITION"


async def test_fail_with_a_short_reason_is_a_validation_error():
    repo = repo_with(JobStatus.STARTED)
    response = await post("1/fail", WORKER, repo, reason="no")
    assert response.status_code == 400
    assert response.json()["code"] == "VALIDATION_FAILED"
    assert "reason" in response.json()["errors"]
    assert repo.changes == []


async def test_fail_rejects_fields_it_does_not_define():
    """Z6: a body field we do not define (like status) is rejected, not trusted."""
    repo = repo_with(JobStatus.STARTED)
    response = await post("1/fail", WORKER, repo, reason="Gate was locked", status="Completed")
    assert response.status_code == 400
    assert repo.changes == []


async def test_fail_accepts_the_client_request_id_the_offline_app_sends():
    repo = repo_with(JobStatus.STARTED)
    body = {"reason": "Gate was locked", "clientRequestId": "6f1c2d3e-0000-4000-8000-000000000001"}
    response = await post("1/fail", WORKER, repo, **body)
    assert response.status_code == 200
    assert response.json()["failureReason"] == "Gate was locked"


@pytest.mark.parametrize(
    ("action", "body"),
    [("assign", {"staffId": 7, "version": 1}), ("unassign", {"version": 1})],
)
async def test_field_worker_cannot_assign_or_unassign(action, body):
    """Z2: a field worker is refused and nothing changes."""
    repo = repo_with(JobStatus.ASSIGNED)
    response = await post(f"1/{action}", WORKER, repo, **body)
    assert response.status_code == 403
    assert response.json()["code"] == "FORBIDDEN"
    assert repo.assignments == []


async def test_planner_assigns_and_gets_the_new_status():
    repo = FakeJobStatusRepository()
    repo.add_job(JobStatus.CREATED, assigned_to=None)
    response = await post("1/assign", PLANNER, repo, staffId=WORKER.id, version=1)
    assert response.status_code == 200
    assert response.json() == {"id": 1, "status": "Assigned", "failureReason": None}


async def test_planner_unassigns():
    response = await post("1/unassign", PLANNER, repo_with(JobStatus.ASSIGNED), version=1)
    assert response.status_code == 200
    assert response.json()["status"] == "Created"


async def test_assign_to_a_user_who_is_not_field_staff_is_a_validation_error():
    repo = FakeJobStatusRepository()
    repo.add_job(JobStatus.CREATED, assigned_to=None)
    response = await post("1/assign", PLANNER, repo, staffId=PLANNER.id, version=1)
    assert response.status_code == 400
    assert "staffId" in response.json()["errors"]


@pytest.mark.parametrize(
    "body",
    [
        {"staffId": 7},
        {"version": 1},
        {"staffId": 7, "version": 0},
        {"staffId": 7, "version": 1, "status": "Started"},
    ],
)
async def test_assign_rejects_missing_or_unknown_fields(body):
    """Z6: a missing version, or a field we do not define, is a 400 and changes nothing."""
    repo = FakeJobStatusRepository()
    repo.add_job(JobStatus.CREATED, assigned_to=None)
    response = await post("1/assign", PLANNER, repo, **body)
    assert response.status_code == 400
    assert repo.assignments == []


async def test_a_stale_assign_returns_409_with_the_current_state():
    repo = FakeJobStatusRepository()
    repo.add_job(JobStatus.CREATED, assigned_to=None)
    repo.still_in_old_status = False
    repo.snapshot = JobSnapshot(
        id=1,
        status=JobStatus.ASSIGNED,
        version=2,
        assigned_to=WORKER.id,
        assigned_to_name=WORKER.full_name,
        last_changed_by="Hira Planner",
        last_changed_at=datetime(2026, 12, 15, 9, 30),
        last_note="Assigned to Usman Worker",
    )
    response = await post("1/assign", PLANNER, repo, staffId=WORKER.id, version=1)
    body = response.json()
    assert response.status_code == 409
    assert body["code"] == "CONCURRENT_MODIFICATION"
    assert body["current"]["version"] == 2
    assert body["current"]["lastChange"]["changedBy"] == "Hira Planner"


RID = "6f1c2d3e-0000-4000-8000-000000000001"


async def test_start_without_a_body_still_works():
    response = await post("1/start", WORKER, repo_with(JobStatus.ASSIGNED))
    assert response.status_code == 200


async def test_a_repeated_start_with_the_same_id_returns_200_and_the_same_body():
    repo = repo_with(JobStatus.ASSIGNED)
    first = await post("1/start", WORKER, repo, clientRequestId=RID)
    again = await post("1/start", WORKER, repo, clientRequestId=RID)
    assert (first.status_code, again.status_code) == (200, 200)
    assert again.json() == first.json() == {"id": 1, "status": "Started", "failureReason": None}
    assert len(repo.changes) == 1


async def test_a_repeated_fail_with_the_same_id_returns_the_first_answer():
    repo = repo_with(JobStatus.STARTED)
    body = {"reason": "Gate was locked", "clientRequestId": RID}
    first = await post("1/fail", WORKER, repo, **body)
    again = await post("1/fail", WORKER, repo, **body)
    assert again.status_code == 200
    assert again.json() == first.json()
    assert len(repo.changes) == 1


async def test_the_same_id_for_a_different_request_is_422():
    repo = repo_with(JobStatus.STARTED)
    await post("1/complete", WORKER, repo, clientRequestId=RID)
    response = await post("1/fail", WORKER, repo, reason="Gate was locked", clientRequestId=RID)
    assert response.status_code == 422
    assert response.json()["code"] == "IDEMPOTENCY_KEY_REUSED"
    assert len(repo.changes) == 1


@pytest.mark.parametrize("action", ["start", "complete"])
async def test_a_client_request_id_that_is_not_a_uuid_is_a_validation_error(action):
    repo = repo_with(JobStatus.ASSIGNED)
    response = await post(f"1/{action}", WORKER, repo, clientRequestId="not-a-uuid")
    assert response.status_code == 400
    assert response.json()["code"] == "VALIDATION_FAILED"
    assert repo.changes == []


async def test_start_rejects_fields_it_does_not_define():
    repo = repo_with(JobStatus.ASSIGNED)
    response = await post("1/start", WORKER, repo, status="Completed")
    assert response.status_code == 400
    assert repo.changes == []
