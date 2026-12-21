import io
import json
import logging
import uuid

import pytest
import structlog
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient
from structlog.testing import capture_logs

from app.api.deps import get_user_repository
from app.core.config import Settings, get_settings
from app.core.logging import CorrelationIdMiddleware, configure_logging
from app.core.security import create_access_token
from app.main import create_app
from tests.fakes import FakeUserRepository

HEADER = "X-Correlation-Id"
settings = Settings(jwt_secret="test-only-secret-that-is-long-enough-123456")


def build_app() -> FastAPI:
    app = create_app()
    app.dependency_overrides[get_settings] = lambda: settings
    app.dependency_overrides[get_user_repository] = lambda: FakeUserRepository()

    @app.get("/api/_boom")
    async def boom() -> None:
        logging.getLogger("some.library").warning("about to fail")
        raise RuntimeError("boom")

    return app


def client_for(app: FastAPI) -> AsyncClient:
    transport = ASGITransport(app, raise_app_exceptions=False)
    return AsyncClient(transport=transport, base_url="http://test")


@pytest.fixture
def stream():
    """Capture the real rendered output: JSON lines as production writes them."""
    app = build_app()  # create_app configures logging; override it afterwards
    out = io.StringIO()
    configure_logging("production", out)
    yield app, out
    configure_logging("development")


def lines(out: io.StringIO) -> list[dict]:
    parsed = [json.loads(line) for line in out.getvalue().splitlines()]
    return [line for line in parsed if line["logger"] != "httpx"]  # the test client's own log


async def test_a_correlation_id_is_generated_and_echoed():
    async with client_for(build_app()) as client:
        response = await client.get("/api/health")
    assert str(uuid.UUID(response.headers[HEADER])) == response.headers[HEADER]


async def test_each_request_gets_its_own_generated_id():
    async with client_for(build_app()) as client:
        first = await client.get("/api/health")
        second = await client.get("/api/health")
    assert first.headers[HEADER] != second.headers[HEADER]


async def test_a_valid_incoming_id_is_reused():
    incoming = str(uuid.uuid4())
    async with client_for(build_app()) as client:
        response = await client.get("/api/health", headers={HEADER: incoming})
    assert response.headers[HEADER] == incoming


@pytest.mark.parametrize(
    "junk",
    [
        "short",
        "x" * 65,
        "has spaces in it",
        "<script>alert(1)</script>",
        "semi;colon=1234",
        ("é" * 10).encode(),
    ],
    ids=["too-short", "too-long", "spaces", "markup", "punctuation", "non-ascii"],
)
async def test_a_junk_incoming_id_is_replaced(junk):
    async with client_for(build_app()) as client:
        response = await client.get("/api/health", headers={HEADER: junk})
    assert response.headers[HEADER] != junk
    uuid.UUID(response.headers[HEADER])


async def test_every_log_line_in_a_request_carries_the_correlation_id():
    app = build_app()  # build first: create_app configures logging
    async with client_for(app) as client:
        with capture_logs(processors=[structlog.contextvars.merge_contextvars]) as logs:
            response = await client.get("/api/health/ready")  # logs a warning itself
    assert response.status_code == 503
    assert len(logs) >= 2
    assert {line["correlationId"] for line in logs} == {response.headers[HEADER]}


async def test_the_request_line_has_method_path_status_and_duration(stream):
    app, out = stream
    async with client_for(app) as client:
        response = await client.get("/api/health", params={"token": "s3cret-in-the-url"})
    (line,) = lines(out)
    assert line["event"] == "request"
    assert (line["method"], line["path"], line["status"]) == ("GET", "/api/health", 200)
    assert line["durationMs"] >= 0
    assert line["correlationId"] == response.headers[HEADER]
    assert "userId" not in line
    assert "s3cret-in-the-url" not in json.dumps(lines(out))


async def test_the_request_line_names_the_signed_in_user(stream):
    app, out = stream
    token, _ = create_access_token(4, 0, settings)
    async with client_for(app) as client:
        await client.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"})
    (line,) = lines(out)
    assert (line["path"], line["status"], line["userId"]) == ("/api/auth/me", 200, 4)


async def test_the_next_request_does_not_inherit_the_previous_user(stream):
    app, out = stream
    token, _ = create_access_token(4, 0, settings)
    async with client_for(app) as client:
        await client.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"})
        await client.get("/api/health")
    first, second = lines(out)
    assert first["userId"] == 4
    assert "userId" not in second
    assert first["correlationId"] != second["correlationId"]


async def test_library_and_unhandled_error_logs_carry_the_correlation_id_too(stream):
    app, out = stream
    async with client_for(app) as client:
        response = await client.get("/api/_boom", headers={HEADER: "from-the-caller-1234"})
    assert response.status_code == 500
    assert response.headers[HEADER] == "from-the-caller-1234"
    assert response.json()["correlationId"] == "from-the-caller-1234"
    logged = lines(out)
    assert {"some.library", "app.core.errors", "app.core.logging"} <= {
        line["logger"] for line in logged
    }
    assert {line["correlationId"] for line in logged} == {"from-the-caller-1234"}
    request_line = next(line for line in logged if line["event"] == "request")
    assert (request_line["status"], request_line["level"]) == (500, "error")


async def test_error_bodies_name_the_correlation_id():
    async with client_for(build_app()) as client:
        response = await client.get("/api/auth/me")
    assert response.status_code == 401
    assert response.json()["correlationId"] == response.headers[HEADER]


async def test_no_secret_reaches_the_logs(stream):
    app, out = stream
    secrets = ["Bearer fake.jwt.value", "ff_access=cookie-secret", "hunter2-password"]
    async with client_for(app) as client:
        await client.get("/api/health", headers={"Authorization": secrets[0]})
        await client.get(
            "/api/auth/me", headers={"Cookie": secrets[1], "Authorization": secrets[0]}
        )
        await client.post(
            "/api/auth/login",
            json={"email": "usman@fieldforce.test", "password": "hunter2-password"},
            headers={"Cookie": secrets[1]},
        )
    assert lines(out)
    for secret in [*secrets, "fake.jwt.value", "cookie-secret", "usman@fieldforce.test"]:
        assert secret not in json.dumps(lines(out))
    for line in lines(out):
        assert set(line) <= {
            "event", "level", "logger", "timestamp", "correlationId", "userId",
            "method", "path", "status", "durationMs",
        }  # fmt: skip


async def test_the_middleware_ignores_non_http_scopes():
    seen = []

    async def app(scope, receive, send):
        seen.append(scope["type"])

    await CorrelationIdMiddleware(app)({"type": "lifespan"}, None, None)
    assert seen == ["lifespan"]
