from itertools import product

import pytest

from app.domain.enums import JobAction, JobStatus
from app.domain.exceptions import InvalidTransitionError
from app.services.job_state_machine import JobStateMachine

S, A = JobStatus, JobAction

# The six arrows of the diagram, written out independently of the code under test.
ALLOWED = {
    (S.CREATED, A.ASSIGN): S.ASSIGNED,
    (S.ASSIGNED, A.REASSIGN): S.ASSIGNED,
    (S.ASSIGNED, A.UNASSIGN): S.CREATED,
    (S.ASSIGNED, A.START): S.STARTED,
    (S.STARTED, A.COMPLETE): S.COMPLETED,
    (S.STARTED, A.FAIL): S.FAILED,
}
FORBIDDEN = [pair for pair in product(S, A) if pair not in ALLOWED]


def test_every_status_and_action_is_covered() -> None:
    assert len(ALLOWED) + len(FORBIDDEN) == len(S) * len(A) == 30


@pytest.mark.parametrize(("current", "action"), ALLOWED)
def test_allowed_transition(current: JobStatus, action: JobAction) -> None:
    assert JobStateMachine.next_status(current, action) == ALLOWED[(current, action)]


@pytest.mark.parametrize(("current", "action"), FORBIDDEN)
def test_forbidden_transition_is_rejected(current: JobStatus, action: JobAction) -> None:
    with pytest.raises(InvalidTransitionError):
        JobStateMachine.next_status(current, action)


@pytest.mark.parametrize("final", [S.COMPLETED, S.FAILED])
@pytest.mark.parametrize("action", list(A))
def test_finished_jobs_accept_no_action(final: JobStatus, action: JobAction) -> None:
    with pytest.raises(InvalidTransitionError):
        JobStateMachine.next_status(final, action)


def test_completed_job_cannot_be_started_returns_409() -> None:
    with pytest.raises(InvalidTransitionError) as error:
        JobStateMachine.next_status(S.COMPLETED, A.START)
    assert error.value.status == 409
    assert error.value.code == "INVALID_TRANSITION"
    assert error.value.extra == {"from": "Completed", "to": "Started"}
