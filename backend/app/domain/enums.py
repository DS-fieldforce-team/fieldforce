from enum import StrEnum


class Role(StrEnum):
    ADMIN = "Admin"
    PLANNER = "Planner"
    FIELD_STAFF = "FieldStaff"


class JobStatus(StrEnum):
    """Same five values as the jobs.status column in the database."""

    CREATED = "Created"
    ASSIGNED = "Assigned"
    STARTED = "Started"
    COMPLETED = "Completed"
    FAILED = "Failed"


class JobPriority(StrEnum):
    LOW = "Low"
    NORMAL = "Normal"
    HIGH = "High"
    URGENT = "Urgent"


class JobAction(StrEnum):
    """Things that can change a job's status (docs/specification.md section 6)."""

    ASSIGN = "assign"
    REASSIGN = "reassign"
    UNASSIGN = "unassign"
    START = "start"
    COMPLETE = "complete"
    FAIL = "fail"


class AttentionReason(StrEnum):
    """Why a job is on the dashboard's attention list (docs/specification.md section 8)."""

    OVERDUE = "overdue"
    UNASSIGNED = "unassigned"
