from datetime import date, datetime

import pytest

from app.domain.enums import JobAction
from app.domain.enums import JobStatus as S
from app.domain.exceptions import (
    ConcurrencyError,
    ForbiddenError,
    IdempotencyKeyReusedError,
    InvalidTransitionError,
    JobNotTodayError,
    NotFoundError,
    NotOnDutyError,
    ValidationFailedError,
)
from app.repositories.base import ActionRequest, JobSnapshot
from app.services.job_service import JobService
from tests.fakes import OTHER_WORKER, PLANNER, TODAY, WORKER, FakeJobStatusRepository


def make(status: S, **job: object) -> tuple[JobService, FakeJobStatusRepository, int]:
    repo = FakeJobStatusRepository()
    job_id = repo.add_job(status, **job)  # type: ignore[arg-type]
    return JobService(repo, today=lambda: TODAY), repo, job_id


async def test_start_moves_assigned_to_started_and_writes_history():
    service, repo, job_id = make(S.ASSIGNED)
    result = await service.start(job_id, WORKER)
    assert (result.id, result.status) == (job_id, S.STARTED)
    assert repo.changes == [(job_id, S.ASSIGNED, S.STARTED, WORKER.id, None)]


async def test_start_unknown_job_is_not_found():
    service, _, _ = make(S.ASSIGNED)
    with pytest.raises(NotFoundError):
        await service.start(999, WORKER)


@pytest.mark.parametrize("action", ["start", "complete"])
async def test_only_the_assignee_can_act(action):
    service, repo, job_id = make(S.STARTED, assigned_to=OTHER_WORKER.id)
    with pytest.raises(ForbiddenError, match="someone else"):
        await getattr(service, action)(job_id, WORKER)
    with pytest.raises(ForbiddenError):
        await service.fail(job_id, WORKER, "Gate was locked")
    assert repo.changes == []


async def test_completed_job_cannot_be_started():
    service, repo, job_id = make(S.COMPLETED)
    repo.on_duty = False  # the status error must win over the duty error
    with pytest.raises(InvalidTransitionError):
        await service.start(job_id, WORKER)
    assert repo.changes == []


async def test_start_when_off_duty_is_refused_with_a_clear_message():
    service, repo, job_id = make(S.ASSIGNED)
    repo.on_duty = False
    with pytest.raises(NotOnDutyError, match="Start your duty"):
        await service.start(job_id, WORKER)
    assert repo.changes == []


async def test_start_job_for_another_day_says_which_day():
    service, repo, job_id = make(S.ASSIGNED, job_date=date(2026, 12, 16))
    with pytest.raises(JobNotTodayError, match="16 Dec") as error:
        await service.start(job_id, WORKER)
    assert error.value.status == 409
    assert repo.changes == []


async def test_complete_needs_a_report():
    service, repo, job_id = make(S.STARTED)
    repo.report_exists = False
    with pytest.raises(ValidationFailedError) as error:
        await service.complete(job_id, WORKER)
    assert "report" in error.value.extra["errors"]
    assert repo.changes == []


async def test_complete_with_report_moves_started_to_completed():
    service, repo, job_id = make(S.STARTED)
    result = await service.complete(job_id, WORKER)
    assert result.status == S.COMPLETED
    assert repo.changes == [(job_id, S.STARTED, S.COMPLETED, WORKER.id, None)]


async def test_complete_an_assigned_job_is_an_invalid_transition():
    service, _, job_id = make(S.ASSIGNED)
    with pytest.raises(InvalidTransitionError):
        await service.complete(job_id, WORKER)


async def test_fail_saves_the_reason_in_the_job_and_the_history():
    service, repo, job_id = make(S.STARTED)
    result = await service.fail(job_id, WORKER, "Gate was locked")
    assert (result.status, result.failure_reason) == (S.FAILED, "Gate was locked")
    assert repo.changes == [(job_id, S.STARTED, S.FAILED, WORKER.id, "Gate was locked")]


async def test_fail_an_assigned_job_is_an_invalid_transition():
    service, _, job_id = make(S.ASSIGNED)
    with pytest.raises(InvalidTransitionError):
        await service.fail(job_id, WORKER, "Gate was locked")


async def test_a_job_changed_by_someone_else_in_the_meantime_is_a_conflict():
    service, repo, job_id = make(S.ASSIGNED)
    repo.still_in_old_status = False
    with pytest.raises(ConcurrencyError):
        await service.start(job_id, WORKER)


async def test_assign_a_created_job_writes_the_worker_and_history_note():
    service, repo, job_id = make(S.CREATED, assigned_to=None)
    result = await service.assign(job_id, WORKER.id, 4, PLANNER)
    assert result.status == S.ASSIGNED
    assert repo.assignments == [
        (job_id, S.CREATED, S.ASSIGNED, WORKER.id, 4, PLANNER.id, "Assigned to Usman Worker")
    ]


async def test_assign_an_assigned_job_is_a_reassign():
    service, repo, job_id = make(S.ASSIGNED, assigned_to=99)
    result = await service.assign(job_id, WORKER.id, 2, PLANNER)
    assert result.status == S.ASSIGNED
    assert repo.assignments[0][:4] == (job_id, S.ASSIGNED, S.ASSIGNED, WORKER.id)


@pytest.mark.parametrize("status", [S.STARTED, S.COMPLETED, S.FAILED])
async def test_assign_after_the_job_started_is_an_invalid_transition(status):
    service, repo, job_id = make(status)
    with pytest.raises(InvalidTransitionError):
        await service.assign(job_id, WORKER.id, 1, PLANNER)
    assert repo.assignments == []


@pytest.mark.parametrize("staff_id", [999, PLANNER.id])
async def test_assign_only_to_an_active_field_worker(staff_id):
    service, repo, job_id = make(S.CREATED, assigned_to=None)
    with pytest.raises(ValidationFailedError, match="active field worker") as error:
        await service.assign(job_id, staff_id, 1, PLANNER)
    assert "staffId" in error.value.extra["errors"]
    assert repo.assignments == []


async def test_assign_unknown_job_is_not_found():
    service, _, _ = make(S.CREATED, assigned_to=None)
    with pytest.raises(NotFoundError):
        await service.assign(999, WORKER.id, 1, PLANNER)


async def test_unassign_clears_the_worker_and_returns_to_created():
    service, repo, job_id = make(S.ASSIGNED)
    result = await service.unassign(job_id, 3, PLANNER)
    assert result.status == S.CREATED
    assert repo.assignments == [(job_id, S.ASSIGNED, S.CREATED, None, 3, PLANNER.id, "Unassigned")]


@pytest.mark.parametrize("status", [S.CREATED, S.STARTED, S.COMPLETED, S.FAILED])
async def test_unassign_only_works_on_an_assigned_job(status):
    service, repo, job_id = make(status)
    with pytest.raises(InvalidTransitionError):
        await service.unassign(job_id, 1, PLANNER)
    assert repo.assignments == []


async def test_assign_with_an_old_version_is_a_conflict():
    service, repo, job_id = make(S.CREATED, assigned_to=None)
    repo.still_in_old_status = False  # the repository reports the version or status moved on
    with pytest.raises(ConcurrencyError):
        await service.assign(job_id, WORKER.id, 1, PLANNER)


async def test_assign_to_the_current_worker_changes_and_writes_nothing():
    service, repo, job_id = make(S.ASSIGNED)  # already assigned to WORKER
    result = await service.assign(job_id, WORKER.id, 1, PLANNER)
    assert (result.id, result.status) == (job_id, S.ASSIGNED)
    assert repo.assignments == []


def hira_changed_it() -> JobSnapshot:
    return JobSnapshot(
        id=1,
        status=S.ASSIGNED,
        version=3,
        assigned_to=8,
        assigned_to_name="Bilal Worker",
        last_changed_by="Hira Planner",
        last_changed_at=datetime(2026, 12, 15, 9, 30),
        last_note="Assigned to Bilal Worker",
    )


async def test_a_lost_race_returns_the_current_state_and_the_last_change():
    service, repo, job_id = make(S.CREATED, assigned_to=None)
    repo.still_in_old_status = False
    repo.snapshot = hira_changed_it()
    with pytest.raises(ConcurrencyError) as error:
        await service.assign(job_id, WORKER.id, 1, PLANNER)
    assert error.value.status == 409
    assert error.value.extra["current"] == {
        "id": 1,
        "status": "Assigned",
        "version": 3,
        "assignedTo": {"id": 8, "fullName": "Bilal Worker"},
        "lastChange": {
            "changedBy": "Hira Planner",
            "changedAt": "2026-12-15T09:30:00Z",
            "note": "Assigned to Bilal Worker",
        },
    }


async def test_a_lost_race_on_a_field_action_also_returns_the_current_state():
    service, repo, job_id = make(S.ASSIGNED)
    repo.still_in_old_status = False
    repo.snapshot = hira_changed_it()
    with pytest.raises(ConcurrencyError) as error:
        await service.start(job_id, WORKER)
    assert error.value.extra["current"]["version"] == 3


async def test_a_lost_race_on_a_deleted_job_has_no_current_state():
    service, repo, job_id = make(S.CREATED, assigned_to=None)
    repo.still_in_old_status = False  # and the snapshot is None: the job is gone
    with pytest.raises(ConcurrencyError) as error:
        await service.assign(job_id, WORKER.id, 1, PLANNER)
    assert "current" not in error.value.extra


RID = "6f1c2d3e-0000-4000-8000-000000000001"


async def test_start_repeated_with_the_same_id_returns_the_first_answer_and_writes_once():
    service, repo, job_id = make(S.ASSIGNED)
    first = await service.start(job_id, WORKER, RID)
    again = await service.start(job_id, WORKER, RID)
    assert again == first
    assert again.status == S.STARTED
    assert len(repo.changes) == 1


async def test_start_repeated_without_an_id_is_still_refused():
    service, _, job_id = make(S.ASSIGNED)
    await service.start(job_id, WORKER)
    with pytest.raises(InvalidTransitionError):
        await service.start(job_id, WORKER)


async def test_a_new_id_on_a_job_already_started_is_a_real_conflict():
    service, _, job_id = make(S.ASSIGNED)
    await service.start(job_id, WORKER, RID)
    with pytest.raises(InvalidTransitionError):
        await service.start(job_id, WORKER, "6f1c2d3e-0000-4000-8000-000000000002")


async def test_complete_repeated_with_the_same_id_returns_the_first_answer():
    service, repo, job_id = make(S.STARTED)
    first = await service.complete(job_id, WORKER, RID)
    again = await service.complete(job_id, WORKER, RID)
    assert again == first
    assert again.status == S.COMPLETED
    assert len(repo.changes) == 1


async def test_fail_repeated_with_the_same_id_returns_the_first_reason():
    service, repo, job_id = make(S.STARTED)
    first = await service.fail(job_id, WORKER, "Gate was locked", RID)
    again = await service.fail(job_id, WORKER, "Gate was locked", RID)
    assert again == first
    assert again.failure_reason == "Gate was locked"
    assert len(repo.changes) == 1


async def test_an_action_without_an_id_remembers_nothing():
    service, repo, job_id = make(S.ASSIGNED)
    await service.start(job_id, WORKER)
    assert repo.requests == {}


async def test_the_same_id_for_another_job_is_refused():
    service, repo, job_id = make(S.ASSIGNED)
    repo.add_job(S.ASSIGNED, job_id=2)
    await service.start(job_id, WORKER, RID)
    with pytest.raises(IdempotencyKeyReusedError):
        await service.start(2, WORKER, RID)
    assert len(repo.changes) == 1


async def test_the_same_id_for_another_action_is_refused():
    service, repo, job_id = make(S.STARTED)
    await service.complete(job_id, WORKER, RID)
    with pytest.raises(IdempotencyKeyReusedError):
        await service.fail(job_id, WORKER, "Gate was locked", RID)
    assert len(repo.changes) == 1


async def test_the_same_id_with_another_reason_is_refused():
    service, repo, job_id = make(S.STARTED)
    await service.fail(job_id, WORKER, "Gate was locked", RID)
    with pytest.raises(IdempotencyKeyReusedError):
        await service.fail(job_id, WORKER, "Customer cancelled", RID)
    assert len(repo.changes) == 1


async def test_another_worker_cannot_replay_someone_elses_id():
    """Z-style check: an id never hands one worker's answer to a different worker."""
    service, repo, job_id = make(S.ASSIGNED)
    await service.start(job_id, WORKER, RID)
    with pytest.raises(IdempotencyKeyReusedError):
        await service.start(job_id, OTHER_WORKER, RID)


async def test_two_identical_requests_at_once_the_loser_gets_the_winners_answer():
    service, repo, job_id = make(S.ASSIGNED)
    repo.lose_race_to = ActionRequest(
        client_request_id=RID,
        user_id=WORKER.id,
        job_id=job_id,
        action=JobAction.START,
        result_status=S.STARTED,
    )
    result = await service.start(job_id, WORKER, RID)
    assert (result.id, result.status) == (job_id, S.STARTED)
    assert repo.changes == []


async def test_a_lost_race_with_a_different_request_is_still_a_conflict():
    service, repo, job_id = make(S.ASSIGNED)
    repo.still_in_old_status = False
    with pytest.raises(ConcurrencyError):
        await service.start(job_id, WORKER, RID)
