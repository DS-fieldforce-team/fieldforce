"""Repository interfaces. Unit tests pass fakes that satisfy these."""

from typing import Protocol

from pydantic import BaseModel, ConfigDict

from app.domain.enums import Role


class CurrentUser(BaseModel):
    """The authenticated user, as routes and services see them."""

    model_config = ConfigDict(frozen=True)

    id: int
    full_name: str
    email: str
    role: Role


class UserRepository(Protocol):
    """Queries on the users table."""

    async def first_active_by_role(self, role: Role) -> CurrentUser | None:
        """Return the oldest active user with this role."""
        ...
