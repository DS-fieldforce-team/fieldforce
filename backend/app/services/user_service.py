"""User management rules for administrator endpoints."""

from app.core.security import hash_password
from app.domain.enums import Role
from app.domain.exceptions import NotFoundError
from app.repositories.base import ManagedUser, UserRepository


class UserService:
    def __init__(self, users: UserRepository) -> None:
        self.users = users

    async def list_users(
        self,
        role: Role | None,
        is_active: bool | None,
        search: str | None,
        page: int,
        page_size: int,
    ) -> tuple[list[ManagedUser], int]:
        """Return one filtered, paginated page of users."""
        return await self.users.list_users(
            role, is_active, search, page_size, (page - 1) * page_size
        )

    async def get_user(self, user_id: int) -> ManagedUser:
        """Return a user or raise when that ID does not exist."""
        user = await self.users.get_user(user_id)
        if user is None:
            raise NotFoundError("User not found.")
        return user

    async def create_user(
        self, full_name: str, email: str, password: str, role: Role
    ) -> ManagedUser:
        """Hash the new password and create a user."""
        password_hash = await hash_password(password)
        return await self.users.create_user(full_name, email, password_hash, role)

    async def update_user(
        self,
        user_id: int,
        full_name: str,
        email: str,
        role: Role,
        is_active: bool,
    ) -> ManagedUser:
        """Update a user and revoke their tokens if role or active status changes."""
        updated = await self.users.update_user(user_id, full_name, email, role, is_active)
        if updated is None:
            raise NotFoundError("User not found.")
        return updated

    async def reset_password(self, user_id: int, new_password: str) -> None:
        """Hash a replacement password and revoke the user's existing tokens."""
        password_hash = await hash_password(new_password)
        if not await self.users.reset_password(user_id, password_hash):
            raise NotFoundError("User not found.")
