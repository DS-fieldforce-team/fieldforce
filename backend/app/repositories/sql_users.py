from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncConnection

from app.domain.enums import Role
from app.domain.exceptions import DuplicateEmailError
from app.repositories.base import AuthUser, LoginUser, ManagedUser

GET_FOR_LOGIN = text("""
    SELECT id, full_name, email, role, password_hash, is_active, token_version,
           must_change_password
    FROM users
    WHERE email = :email
""")

GET_AUTH_USER = text("""
    SELECT id, full_name, email, role, is_active, token_version, must_change_password
    FROM users
    WHERE id = :user_id
""")

BUMP_TOKEN_VERSION = text("""
    UPDATE users SET token_version = token_version + 1 WHERE id = :user_id
""")

LIST_USERS = text("""
    SELECT id, full_name, email, role, is_active
    FROM users
    WHERE (:role IS NULL OR role = :role)
      AND (:is_active IS NULL OR is_active = :is_active)
      AND (
          :search IS NULL
          OR full_name LIKE :search
          OR email LIKE :search
      )
    ORDER BY full_name, id
    LIMIT :limit OFFSET :offset
""")

COUNT_USERS = text("""
    SELECT COUNT(*)
    FROM users
    WHERE (:role IS NULL OR role = :role)
      AND (:is_active IS NULL OR is_active = :is_active)
      AND (
          :search IS NULL
          OR full_name LIKE :search
          OR email LIKE :search
      )
""")

GET_USER = text("""
    SELECT id, full_name, email, role, is_active
    FROM users
    WHERE id = :user_id
""")

CREATE_USER = text("""
    INSERT INTO users (full_name, email, password_hash, role, must_change_password)
    VALUES (:full_name, :email, :password_hash, :role, TRUE)
""")

UPDATE_USER = text("""
    UPDATE users
    SET full_name = :full_name, email = :email
    WHERE id = :user_id AND role = :role AND is_active = :is_active
""")

UPDATE_USER_AND_REVOKE = text("""
    UPDATE users
    SET full_name = :full_name,
        email = :email,
        role = :role,
        is_active = :is_active,
        token_version = token_version + 1
    WHERE id = :user_id AND (role <> :role OR is_active <> :is_active)
""")

RESET_PASSWORD = text("""
    UPDATE users
    SET password_hash = :password_hash,
        must_change_password = TRUE,
        token_version = token_version + 1
    WHERE id = :user_id
""")

CHANGE_OWN_PASSWORD = text("""
    UPDATE users
    SET password_hash = :password_hash,
        must_change_password = FALSE,
        token_version = token_version + 1
    WHERE id = :user_id
""")


class SqlUserRepository:
    """UserRepository backed by MySQL."""

    def __init__(self, conn: AsyncConnection) -> None:
        self.conn = conn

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

    async def list_users(
        self,
        role: Role | None,
        is_active: bool | None,
        search: str | None,
        limit: int,
        offset: int,
    ) -> tuple[list[ManagedUser], int]:
        """Return a stable page of matching users and the total matching count."""
        params = {
            "role": role.value if role is not None else None,
            "is_active": is_active,
            "search": f"%{search.strip()}%" if search and search.strip() else None,
        }
        count_result = await self.conn.execute(COUNT_USERS, params)
        total_count = int(count_result.scalar_one())
        result = await self.conn.execute(LIST_USERS, {**params, "limit": limit, "offset": offset})
        users = [ManagedUser.model_validate(dict(row)) for row in result.mappings()]
        return users, total_count

    async def get_user(self, user_id: int) -> ManagedUser | None:
        """Return a managed user, or None."""
        result = await self.conn.execute(GET_USER, {"user_id": user_id})
        row = result.mappings().first()
        return None if row is None else ManagedUser.model_validate(dict(row))

    async def create_user(
        self, full_name: str, email: str, password_hash: str, role: Role
    ) -> ManagedUser:
        """Create a user and return it without its password hash."""
        try:
            result = await self.conn.execute(
                CREATE_USER,
                {
                    "full_name": full_name,
                    "email": email,
                    "password_hash": password_hash,
                    "role": role.value,
                },
            )
        except IntegrityError as error:
            await self.conn.rollback()
            if _is_duplicate_email(error):
                raise DuplicateEmailError() from error
            raise
        user_id = result.lastrowid
        if user_id is None:
            await self.conn.rollback()
            raise RuntimeError("The database did not return the new user ID.")
        await self.conn.commit()
        user = await self.get_user(user_id)
        if user is None:
            raise RuntimeError("The created user could not be loaded.")
        return user

    async def update_user(
        self,
        user_id: int,
        full_name: str,
        email: str,
        role: Role,
        is_active: bool,
    ) -> ManagedUser | None:
        """Update a user, bumping token_version only when role or active status changes."""
        params = {
            "user_id": user_id,
            "full_name": full_name,
            "email": email,
            "role": role.value,
            "is_active": is_active,
        }
        try:
            result = await self.conn.execute(UPDATE_USER_AND_REVOKE, params)
            if result.rowcount == 0:
                result = await self.conn.execute(UPDATE_USER, params)
        except IntegrityError as error:
            await self.conn.rollback()
            if _is_duplicate_email(error):
                raise DuplicateEmailError() from error
            raise
        if result.rowcount == 0:
            user = await self.get_user(user_id)
            if user is None:
                await self.conn.rollback()
                return None
            await self.conn.commit()
            return user
        await self.conn.commit()
        return await self.get_user(user_id)

    async def reset_password(self, user_id: int, password_hash: str) -> bool:
        """Replace a password and revoke existing tokens in the same statement."""
        result = await self.conn.execute(
            RESET_PASSWORD, {"user_id": user_id, "password_hash": password_hash}
        )
        if result.rowcount == 0:
            await self.conn.rollback()
            return False
        await self.conn.commit()
        return True

    async def change_own_password(self, user_id: int, password_hash: str) -> bool:
        """Replace a password, clear the temporary flag and revoke old tokens in one statement."""
        result = await self.conn.execute(
            CHANGE_OWN_PASSWORD, {"user_id": user_id, "password_hash": password_hash}
        )
        if result.rowcount == 0:
            await self.conn.rollback()
            return False
        await self.conn.commit()
        return True


def _is_duplicate_email(error: IntegrityError) -> bool:
    """Identify a unique-email violation without hiding other database errors."""
    message = str(error.orig).lower()
    code = getattr(error.orig, "args", (None,))[0]
    return code in (1062, 2067) or "users.email" in message
