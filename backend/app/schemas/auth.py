from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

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
