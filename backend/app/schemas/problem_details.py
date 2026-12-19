"""RFC 7807-style problem response model used by the API error handlers."""

from pydantic import BaseModel, ConfigDict, Field


class ProblemDetails(BaseModel):
    """The stable fields present on every API error response."""

    type: str = Field(description="URI identifying the problem type.")
    title: str = Field(description="Short, human-readable problem summary.")
    status: int = Field(description="HTTP status code.")
    code: str = Field(description="Stable FieldForce error code.")
    detail: str = Field(description="Human-readable explanation of this occurrence.")
    correlationId: str | None = Field(
        default=None,
        description="The request's X-Correlation-Id, to quote when reporting a problem.",
    )
    errors: dict[str, list[str]] | None = Field(
        default=None,
        description="Field-level validation messages, when applicable.",
    )

    model_config = ConfigDict(
        extra="allow",
        populate_by_name=True,
        json_schema_extra={
            "examples": [
                {
                    "type": "https://fieldforce/errors/validation-failed",
                    "title": "Validation failed",
                    "status": 400,
                    "code": "VALIDATION_FAILED",
                    "detail": "Check the fields.",
                    "errors": {"title": ["This field cannot be blank."]},
                }
            ]
        },
    )
