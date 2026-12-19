"""Login and reset-password are limited to 5 attempts a minute per client address (#41).

A4 (the sixth login is 429) is in test_auth_routes.py; the reset-password limit is in
test_user_routes.py. These tests cover who is counted as "the same client".
"""

import pytest
from httpx import ASGITransport, AsyncClient, Response

from app.core.rate_limit import LOGIN_LIMIT_PER_MINUTE
from tests.fakes import PASSWORD
from tests.security.test_auth_routes import Api

ATTEMPTS = LOGIN_LIMIT_PER_MINUTE
WRONG = "wrong-password-1"
INTERNET_CLIENT = "203.0.113.9"  # documentation range: a public address
OTHER_CLIENT = "203.0.113.10"
PROXY = "172.18.0.5"  # a Docker network address: the nginx container


def client_at(api: Api, address: str) -> AsyncClient:
    """A client whose TCP peer is `address`."""
    return AsyncClient(
        transport=ASGITransport(api.app, client=(address, 5000)), base_url="http://test"
    )


async def attempts(
    client: AsyncClient, count: int, forwarded: list[str] | None = None
) -> list[Response]:
    """Send `count` wrong-password logins; `forwarded[i]` is the X-Forwarded-For of the i-th."""
    responses = []
    for i in range(count):
        headers = {"X-Forwarded-For": forwarded[i]} if forwarded else {}
        responses.append(
            await client.post(
                "/api/auth/login",
                json={"email": "usman@fieldforce.test", "password": WRONG},
                headers=headers,
            )
        )
    return responses


def codes(responses: list[Response]) -> list[int]:
    return [r.status_code for r in responses]


async def test_the_limit_response_is_problem_details_with_retry_after():
    api = Api()
    responses = await attempts(client_at(api, INTERNET_CLIENT), ATTEMPTS + 1)
    limited = responses[-1]
    assert codes(responses) == [401] * ATTEMPTS + [429]
    assert limited.headers["content-type"] == "application/problem+json"
    assert limited.json()["code"] == "RATE_LIMITED"
    assert limited.json()["status"] == 429
    assert 0 < int(limited.headers["retry-after"]) <= 60


async def test_a_correct_password_is_also_refused_once_the_limit_is_reached():
    api = Api()
    client = client_at(api, INTERNET_CLIENT)
    await attempts(client, ATTEMPTS)
    response = await client.post(
        "/api/auth/login", json={"email": "usman@fieldforce.test", "password": PASSWORD}
    )
    assert response.status_code == 429
    assert "ff_access" not in response.cookies


async def test_another_address_is_not_affected():
    api = Api()
    await attempts(client_at(api, INTERNET_CLIENT), ATTEMPTS + 1)
    other = await attempts(client_at(api, OTHER_CLIENT), 1)
    assert codes(other) == [401]


async def test_the_counter_starts_again_after_the_minute(monkeypatch: pytest.MonkeyPatch):
    clock = {"now": 1_000_000.0}

    class FakeTime:
        @staticmethod
        def time() -> float:
            return clock["now"]

    monkeypatch.setattr("limits.storage.memory.time", FakeTime)
    client = client_at(Api(), INTERNET_CLIENT)
    assert codes(await attempts(client, ATTEMPTS + 1))[-1] == 429
    clock["now"] += 61
    assert codes(await attempts(client, 1)) == [401]


async def test_a_forged_forwarded_for_from_a_direct_client_does_not_dodge_the_limit():
    forged = [f"198.51.100.{n}" for n in range(ATTEMPTS + 1)]
    responses = await attempts(client_at(Api(), INTERNET_CLIENT), ATTEMPTS + 1, forged)
    assert codes(responses) == [401] * ATTEMPTS + [429]


async def test_behind_the_proxy_each_real_client_has_its_own_count():
    api = Api()
    client = client_at(api, PROXY)
    first = await attempts(client, ATTEMPTS + 1, [INTERNET_CLIENT] * (ATTEMPTS + 1))
    second = await attempts(client, 1, [OTHER_CLIENT])
    assert codes(first) == [401] * ATTEMPTS + [429]
    assert codes(second) == [401]


async def test_behind_the_proxy_a_forged_first_address_does_not_dodge_the_limit():
    # nginx appends the address it saw, so an attacker's own value is only ever the left part
    chain = [f"192.0.2.{n}, {INTERNET_CLIENT}, 172.18.0.9" for n in range(ATTEMPTS + 1)]
    responses = await attempts(client_at(Api(), PROXY), ATTEMPTS + 1, chain)
    assert codes(responses) == [401] * ATTEMPTS + [429]


async def test_behind_the_proxy_junk_in_the_header_falls_back_to_the_proxy_address():
    junk = [f"not-an-address-{n}" for n in range(ATTEMPTS + 1)]
    responses = await attempts(client_at(Api(), PROXY), ATTEMPTS + 1, junk)
    assert codes(responses) == [401] * ATTEMPTS + [429]


async def test_an_ipv6_network_counts_as_one_client():
    api = Api()
    client = client_at(api, PROXY)
    same_network = [f"2001:db8:1:2::{n:x}" for n in range(1, ATTEMPTS + 2)]
    responses = await attempts(client, ATTEMPTS + 1, same_network)
    assert codes(responses) == [401] * ATTEMPTS + [429]


async def test_the_development_token_route_shares_the_login_limit():
    api = Api()
    client = client_at(api, INTERNET_CLIENT)
    await attempts(client, ATTEMPTS - 1)
    form = {"username": "usman@fieldforce.test", "password": WRONG}
    token_codes = [(await client.post("/api/auth/token", data=form)).status_code for _ in range(2)]
    assert token_codes == [401, 429]
