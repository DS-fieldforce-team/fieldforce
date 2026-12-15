from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncConnection

from app.domain.enums import Role
from app.repositories.base import AuthUser, CurrentUser, LoginUser

FIRST_ACTIVE_BY_ROLE = text("""
    SELECT id, full_name, email, role
    FROM users
    WHERE role = :role AND is_active = TRUE
    ORDER BY id
    LIMIT 1
""")


GET_FOR_LOGIN = text("""
    SELECT id, full_name, email, role, password_hash, is_active, token_version
    FROM users
    WHERE email = :email
""")

GET_AUTH_USER = text("""
    SELECT id, full_name, email, role, is_active, token_version
    FROM users
    WHERE id = :user_id
""")

BUMP_TOKEN_VERSION = text("""
    UPDATE users SET token_version = token_version + 1 WHERE id = :user_id
""")


class SqlUserRepository:
    """UserRepository backed by MySQL."""

    def __init__(self, conn: AsyncConnection) -> None:
        self.conn = conn

    async def first_active_by_role(self, role: Role) -> CurrentUser | None:
        """Return the oldest active user with this role."""
        result = await self.conn.execute(FIRST_ACTIVE_BY_ROLE, {"role": role.value})
        row = result.mappings().first()
        if row is None:
            return None
        return CurrentUser.model_validate(dict(row))

    async def get_for_login(self, email: str) -> LoginUser | None:
        """Return the user with this email, or None."""
        result = await self.conn.execute(GET_FOR_LOGIN, {"email": email})
        row = result.mappings().first()
        return None if row is None else LoginUser.model_validate(dict(row))

    async def get_auth_user(self, user_id: int) -> AuthUser | None:
        """Return the user's current role, active flag and token_version, or None."""
        result = await self.conn.execute(GET_AUTH_USER, {"user_id": user_id})
        row = result.mappings().first()
        return None if row is None else AuthUser.model_validate(dict(row))

    async def bump_token_version(self, user_id: int) -> None:
        """Add 1 to token_version, which makes every token issued so far invalid."""
        await self.conn.execute(BUMP_TOKEN_VERSION, {"user_id": user_id})
        await self.conn.commit()
