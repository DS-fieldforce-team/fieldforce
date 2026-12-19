from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.domain.enums import Role


class LoginIn(BaseModel):
    """Body of POST /auth/login. The length limits keep a huge body from costing bcrypt time."""

    model_config = ConfigDict(
        extra="forbid",
        json_schema_extra={
            "examples": [{"email": "planner@fieldforce.test", "password": "Example-Password1"}]
        },
    )

    email: str = Field(min_length=1, max_length=254)
    password: str = Field(min_length=1, max_length=128)


class ChangePasswordIn(BaseModel):
    """Body of POST /auth/change-password."""

    model_config = ConfigDict(
        extra="forbid",
        populate_by_name=True,
        json_schema_extra={
            "examples": [
                {"currentPassword": "Old-Example-Password1", "newPassword": "New-Example-Password2"}
            ]
        },
    )

    current_password: str = Field(alias="currentPassword", min_length=1, max_length=128)
    new_password: str = Field(alias="newPassword", min_length=8, max_length=72)

    @field_validator("new_password")
    @classmethod
    def validate_password_bytes(cls, value: str) -> str:
        if len(value.encode()) > 72:
            raise ValueError("Password must be at most 72 bytes.")
        return value


class SessionUser(BaseModel):
    model_config = ConfigDict(populate_by_name=True, from_attributes=True)

    id: int
    full_name: str = Field(serialization_alias="fullName")
    role: Role


class LoginOut(BaseModel):
    """The login response. The token is only in the cookie, never here."""

    model_config = ConfigDict(populate_by_name=True)

    user: SessionUser
    expires_at: datetime = Field(serialization_alias="expiresAt")


class DevTokenOut(BaseModel):
    """Response of the development-only POST /auth/token. The names are fixed by OAuth2."""

    access_token: str
    token_type: str = "bearer"  # noqa: S105 - the OAuth2 word, not a secret
