"""Creating and checking the access token (ADR-0003, technical-design section 6)."""

from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from uuid import uuid4

import jwt

from app.core.config import Settings
from app.domain.exceptions import UnauthorizedError

ALGORITHM = "HS256"
LEEWAY_SECONDS = 60  # allowed clock difference between servers
REQUIRED_CLAIMS = ["exp", "iat", "sub", "tv"]


@dataclass(frozen=True)
class TokenClaims:
    """What a valid token proves: which user, and which token_version it was issued under."""

    user_id: int
    token_version: int


def create_access_token(
    user_id: int, token_version: int, settings: Settings, now: datetime | None = None
) -> tuple[str, datetime]:
    """Sign a token for this user. Returns it and the time it expires.

    The token holds no name, email or role: the role is read from the database on every
    request, so a role change takes effect at once.
    """
    issued_at = now or datetime.now(UTC)
    expires_at = issued_at + timedelta(hours=settings.jwt_expiry_hours)
    payload = {
        "sub": str(user_id),
        "tv": token_version,
        "jti": uuid4().hex,
        "iat": issued_at,
        "exp": expires_at,
        "iss": settings.jwt_issuer,
        "aud": settings.jwt_audience,
    }
    token = jwt.encode(payload, settings.jwt_secret.get_secret_value(), algorithm=ALGORITHM)
    return token, expires_at


def decode_access_token(token: str, settings: Settings) -> TokenClaims:
    """Check the token and return its claims, or raise UnauthorizedError.

    The algorithm is fixed here and never read from the token, which blocks `alg: none`
    and algorithm-switching attacks. Every failure looks the same to the caller.
    """
    try:
        payload = jwt.decode(
            token,
            settings.jwt_secret.get_secret_value(),
            algorithms=[ALGORITHM],
            audience=settings.jwt_audience,
            issuer=settings.jwt_issuer,
            leeway=LEEWAY_SECONDS,
            options={"require": REQUIRED_CLAIMS},
        )
        token_version = payload["tv"]
        if not isinstance(token_version, int) or isinstance(token_version, bool):
            raise ValueError("tv must be an integer")
        return TokenClaims(user_id=int(payload["sub"]), token_version=token_version)
    except (jwt.InvalidTokenError, ValueError) as error:
        raise UnauthorizedError() from error
