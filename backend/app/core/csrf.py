"""Anti-forgery (CSRF) token: random, signed, and tied to one user (ADR-0003).

The API puts the token in a cookie that JavaScript can read. The browser app copies it into the
X-XSRF-TOKEN header on every change request. Another website can make the browser send the
cookie but cannot read it, so it cannot set the matching header.
"""

import hashlib
import hmac
import secrets

from fastapi import Response

from app.core.config import Settings

CSRF_COOKIE = "XSRF-TOKEN"
CSRF_HEADER = "X-XSRF-TOKEN"


def _sign(user_id: int, nonce: str, settings: Settings) -> str:
    # "csrf" keeps this key apart from the JWT signatures made with the same secret
    key = hmac.new(settings.jwt_secret.get_secret_value().encode(), b"csrf", hashlib.sha256)
    return hmac.new(key.digest(), f"{user_id}:{nonce}".encode(), hashlib.sha256).hexdigest()


def make_csrf_token(user_id: int, settings: Settings) -> str:
    """A new token for this user: `<random>.<signature>`."""
    nonce = secrets.token_urlsafe(32)
    return f"{nonce}.{_sign(user_id, nonce, settings)}"


def csrf_token_is_valid(token: str, user_id: int, settings: Settings) -> bool:
    """True if the token was made by us for this user."""
    nonce, _, signature = token.rpartition(".")
    if not nonce:
        return False
    return hmac.compare_digest(signature, _sign(user_id, nonce, settings))


def set_csrf_cookie(response: Response, user_id: int, settings: Settings) -> None:
    """Issue a fresh token. Not HttpOnly on purpose: the app must read it."""
    response.set_cookie(
        CSRF_COOKIE,
        make_csrf_token(user_id, settings),
        max_age=settings.jwt_expiry_hours * 3600,
        path="/",
        secure=settings.cookie_secure,
        httponly=False,
        samesite="strict",
    )
