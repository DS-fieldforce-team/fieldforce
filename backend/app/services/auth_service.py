"""Login and logout rules (docs/technical-design.md section 6)."""

from dataclasses import dataclass
from datetime import datetime

from app.core.config import Settings
from app.core.security import DUMMY_HASH, create_access_token, hash_password, verify_password
from app.domain.exceptions import InvalidCredentialsError, UnauthorizedError, ValidationFailedError
from app.repositories.base import CurrentUser, UserRepository


@dataclass(frozen=True)
class LoginResult:
    user: CurrentUser
    token: str
    expires_at: datetime


class AuthService:
    def __init__(self, users: UserRepository, settings: Settings) -> None:
        self.users = users
        self.settings = settings

    async def login(self, email: str, password: str) -> LoginResult:
        """Check the password and issue a token. Every failure is the same error."""
        user = await self.users.get_for_login(email.strip())
        # An unknown email still runs a bcrypt check, so timing does not reveal which emails exist.
        password_ok = await verify_password(password, user.password_hash if user else DUMMY_HASH)
        if user is None or not password_ok or not user.is_active:
            raise InvalidCredentialsError()
        token, expires_at = create_access_token(user.id, user.token_version, self.settings)
        return LoginResult(user=user, token=token, expires_at=expires_at)

    async def logout(self, user_id: int) -> None:
        """End every session of this user: their old tokens stop working at once."""
        await self.users.bump_token_version(user_id)

    async def change_password(
        self, user: CurrentUser, current_password: str, new_password: str
    ) -> LoginResult:
        """Replace the user's own password, end every old session and start a fresh one.

        A wrong current password is a 400 on that field, not a 401: a 401 would make the app
        think the session ended.
        """
        stored = await self.users.get_for_login(user.email)
        if stored is None or not await verify_password(current_password, stored.password_hash):
            raise ValidationFailedError(
                "The current password is wrong.",
                errors={"currentPassword": ["The current password is wrong."]},
            )
        if current_password == new_password:
            raise ValidationFailedError(
                "Choose a password you have not used just now.",
                errors={"newPassword": ["Choose a different password from the current one."]},
            )
        if not await self.users.change_own_password(user.id, await hash_password(new_password)):
            raise UnauthorizedError()
        updated = await self.users.get_auth_user(user.id)
        if updated is None:
            raise UnauthorizedError()
        token, expires_at = create_access_token(updated.id, updated.token_version, self.settings)
        return LoginResult(user=updated, token=token, expires_at=expires_at)
