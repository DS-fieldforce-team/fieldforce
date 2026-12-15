from datetime import date

import pytest

from app.domain.enums import JobStatus as S
from app.domain.exceptions import (
    ConcurrencyError,
    ForbiddenError,
    InvalidTransitionError,
    JobNotTodayError,
    NotFoundError,
    NotOnDutyError,
    ValidationFailedError,
)
from app.services.job_service import JobService
from tests.fakes import OTHER_WORKER, TODAY, WORKER, FakeJobStatusRepository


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
