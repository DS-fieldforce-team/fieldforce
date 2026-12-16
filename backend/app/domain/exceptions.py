"""Domain errors. Services raise these; core/errors.py turns them into ProblemDetails."""


class DomainError(Exception):
    status = 400
    code = "BAD_REQUEST"
    title = "Bad request"

    def __init__(self, detail: str | None = None, **extra: object) -> None:
        super().__init__(detail or self.title)
        self.detail = detail or self.title
        self.extra = extra  # added to the response body, e.g. the current job on a conflict


class UnauthorizedError(DomainError):
    status, code, title = 401, "UNAUTHORIZED", "Not logged in"


class InvalidCredentialsError(DomainError):
    status, code, title = 401, "INVALID_CREDENTIALS", "Wrong email or password"


class ValidationFailedError(DomainError):
    """A rule on the request failed. `errors` maps a field name to messages, like Pydantic's."""

    status, code, title = 400, "VALIDATION_FAILED", "Validation failed"


class DuplicateEmailError(ValidationFailedError):
    """The requested email address is already in use."""

    def __init__(self) -> None:
        super().__init__(
            "An account with this email already exists.",
            errors={"email": ["An account with this email already exists."]},
        )


class CsrfError(DomainError):
    status, code, title = 400, "CSRF_FAILED", "CSRF check failed"


class ForbiddenError(DomainError):
    status, code, title = 403, "FORBIDDEN", "Not allowed"


class NotOnDutyError(DomainError):
    status, code, title = 403, "NOT_ON_DUTY", "You are not on duty"


class NotFoundError(DomainError):
    status, code, title = 404, "NOT_FOUND", "Not found"


class InvalidTransitionError(DomainError):
    status, code, title = 409, "INVALID_TRANSITION", "Invalid status transition"

    def __init__(self, from_status: str, to_status: str) -> None:
        detail = f"A {from_status} job cannot become {to_status}."
        super().__init__(detail, **{"from": from_status, "to": to_status})


class JobNotTodayError(DomainError):
    status, code, title = 409, "JOB_NOT_TODAY", "Job is not for today"


class ConcurrencyError(DomainError):
    status, code, title = 409, "CONCURRENT_MODIFICATION", "Someone else changed this"


class IdempotencyKeyReusedError(DomainError):
    """The same clientRequestId arrived for a different request than the first time."""

    status, code, title = 422, "IDEMPOTENCY_KEY_REUSED", "Request id already used"


class InUseError(DomainError):
    status, code, title = 409, "IN_USE", "Still in use"
