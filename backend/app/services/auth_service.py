"""Login and logout rules (docs/technical-design.md section 6)."""

from dataclasses import dataclass
from datetime import datetime

from app.core.config import Settings
from app.core.security import DUMMY_HASH, create_access_token, verify_password
from app.domain.exceptions import InvalidCredentialsError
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
