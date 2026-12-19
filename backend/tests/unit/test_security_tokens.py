from datetime import UTC, datetime, timedelta

import jwt
import pytest
from pydantic import ValidationError

from app.core.config import PLACEHOLDER_SECRET, Settings
from app.core.security import ALGORITHM, TokenClaims, create_access_token, decode_access_token
from app.domain.exceptions import UnauthorizedError

SECRET = "test-only-secret-that-is-long-enough-123456"
settings = Settings(jwt_secret=SECRET)


def now() -> datetime:
    """The current time, read when a test builds its token (not once when this file loads).

    A time fixed at import grows old while the other tests run. A token meant to be 30 seconds
    expired then looked minutes expired, and the one-minute leeway test failed on slow machines.
    """
    return datetime.now(UTC)


def payload(**changes: object) -> dict[str, object]:
    """A valid payload; tests change one thing at a time."""
    claims: dict[str, object] = {
        "sub": "7",
        "tv": 0,
        "iat": now(),
        "exp": now() + timedelta(hours=8),
        "iss": settings.jwt_issuer,
        "aud": settings.jwt_audience,
    }
    claims.update(changes)
    return {k: v for k, v in claims.items() if v is not None}  # None removes a claim


def sign(claims: dict[str, object], key: str = SECRET, algorithm: str = ALGORITHM) -> str:
    return jwt.encode(claims, key, algorithm=algorithm)


def test_a_token_we_created_is_accepted():
    token, expires_at = create_access_token(7, 3, settings)
    assert decode_access_token(token, settings) == TokenClaims(user_id=7, token_version=3)
    assert timedelta(hours=7, minutes=59) < expires_at - datetime.now(UTC) <= timedelta(hours=8)


def test_the_token_holds_no_personal_data_and_no_role():
    token, _ = create_access_token(7, 3, settings)
    claims = jwt.decode(token, options={"verify_signature": False})
    assert set(claims) == {"sub", "tv", "jti", "iat", "exp", "iss", "aud"}


def test_each_token_has_its_own_id():
    first, _ = create_access_token(7, 0, settings)
    second, _ = create_access_token(7, 0, settings)
    ids = [jwt.decode(t, options={"verify_signature": False})["jti"] for t in (first, second)]
    assert ids[0] != ids[1]


def test_a_token_with_alg_none_is_rejected():
    token = jwt.encode(payload(), key=None, algorithm="none")
    with pytest.raises(UnauthorizedError):
        decode_access_token(token, settings)


def test_a_token_signed_with_another_key_is_rejected():
    token = sign(payload(), key="another-secret-that-is-also-long-enough-999")
    with pytest.raises(UnauthorizedError):
        decode_access_token(token, settings)


def test_a_token_signed_with_another_algorithm_is_rejected():
    long_key = "k" * 64  # HS512 wants a 64-byte key; the right key, the wrong algorithm
    strict = Settings(jwt_secret=long_key)
    with pytest.raises(UnauthorizedError):
        decode_access_token(sign(payload(), key=long_key, algorithm="HS512"), strict)


def test_a_tampered_payload_is_rejected():
    header, _, signature = sign(payload(sub="7")).split(".")
    forged = sign(payload(sub="1")).split(".")[1]
    with pytest.raises(UnauthorizedError):
        decode_access_token(f"{header}.{forged}.{signature}", settings)


def test_an_expired_token_is_rejected():
    with pytest.raises(UnauthorizedError):
        decode_access_token(sign(payload(exp=now() - timedelta(minutes=2))), settings)


def test_a_clock_difference_under_one_minute_is_allowed():
    assert decode_access_token(sign(payload(exp=now() - timedelta(seconds=30))), settings)


@pytest.mark.parametrize("claim", ["aud", "iss"])
def test_a_wrong_audience_or_issuer_is_rejected(claim):
    with pytest.raises(UnauthorizedError):
        decode_access_token(sign(payload(**{claim: "someone-else"})), settings)


@pytest.mark.parametrize("claim", ["aud", "iss", "exp", "iat", "sub", "tv"])
def test_a_token_missing_a_required_claim_is_rejected(claim):
    with pytest.raises(UnauthorizedError):
        decode_access_token(sign(payload(**{claim: None})), settings)


@pytest.mark.parametrize(("claim", "value"), [("sub", "abc"), ("tv", "1"), ("tv", True)])
def test_a_token_with_a_badly_typed_claim_is_rejected(claim, value):
    with pytest.raises(UnauthorizedError):
        decode_access_token(sign(payload(**{claim: value})), settings)


@pytest.mark.parametrize("garbage", ["", "not-a-token", "a.b.c"])
def test_garbage_is_rejected(garbage):
    with pytest.raises(UnauthorizedError):
        decode_access_token(garbage, settings)


def test_the_app_refuses_to_start_without_a_signing_key(monkeypatch):
    monkeypatch.delenv("JWT_SECRET")
    with pytest.raises(ValidationError):
        Settings(_env_file=None)


@pytest.mark.parametrize("secret", ["short", "x" * 31, PLACEHOLDER_SECRET])
def test_the_app_refuses_a_weak_signing_key(secret):
    with pytest.raises(ValidationError):
        Settings(jwt_secret=secret)
