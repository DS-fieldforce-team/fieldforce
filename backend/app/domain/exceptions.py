"""Domain errors. Services raise these; core/errors.py turns them into ProblemDetails."""


class DomainError(Exception):
    status = 400
    code = "BAD_REQUEST"
    title = "Bad request"

    def __init__(self, detail: str | None = None) -> None:
        super().__init__(detail or self.title)
        self.detail = detail or self.title


class UnauthorizedError(DomainError):
    status, code, title = 401, "UNAUTHORIZED", "Not logged in"


class ForbiddenError(DomainError):
    status, code, title = 403, "FORBIDDEN", "Not allowed"


class NotFoundError(DomainError):
    status, code, title = 404, "NOT_FOUND", "Not found"


class InvalidTransitionError(DomainError):
    status, code, title = 409, "INVALID_TRANSITION", "Invalid status transition"


class ConcurrencyError(DomainError):
    status, code, title = 409, "CONCURRENT_MODIFICATION", "Someone else changed this"


class InUseError(DomainError):
    status, code, title = 409, "IN_USE", "Still in use"
