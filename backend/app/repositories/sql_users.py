from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncConnection

from app.domain.enums import Role
from app.repositories.base import CurrentUser

FIRST_ACTIVE_BY_ROLE = text("""
    SELECT id, full_name, email, role
    FROM users
    WHERE role = :role AND is_active = TRUE
    ORDER BY id
    LIMIT 1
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
