"""Which action may move a job from which status to which (docs/specification.md section 6).

This only answers "is this move allowed?". Who may do it, duty, dates, reports and
failure reasons are checked by the job service.
"""

from app.domain.enums import JobAction, JobStatus
from app.domain.exceptions import InvalidTransitionError

# action -> (statuses it is allowed from, status it leads to)
_RULES: dict[JobAction, tuple[frozenset[JobStatus], JobStatus]] = {
    JobAction.ASSIGN: (frozenset({JobStatus.CREATED}), JobStatus.ASSIGNED),
    JobAction.REASSIGN: (frozenset({JobStatus.ASSIGNED}), JobStatus.ASSIGNED),
    JobAction.UNASSIGN: (frozenset({JobStatus.ASSIGNED}), JobStatus.CREATED),
    JobAction.START: (frozenset({JobStatus.ASSIGNED}), JobStatus.STARTED),
    JobAction.COMPLETE: (frozenset({JobStatus.STARTED}), JobStatus.COMPLETED),
    JobAction.FAIL: (frozenset({JobStatus.STARTED}), JobStatus.FAILED),
}


class JobStateMachine:
    @staticmethod
    def next_status(current: JobStatus, action: JobAction) -> JobStatus:
        """Return the status after `action`, or raise InvalidTransitionError (409)."""
        allowed_from, target = _RULES[action]
        if current not in allowed_from:
            raise InvalidTransitionError(current.value, target.value)
        return target
