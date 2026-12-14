import pytest
from fastapi import FastAPI, HTTPException
from httpx import ASGITransport, AsyncClient
from pydantic import BaseModel

from app.core.errors import register_error_handlers
from app.domain import exceptions as errors


class Item(BaseModel):
    title: str


def build_app(raised: Exception | None = None) -> FastAPI:
    app = FastAPI()
    register_error_handlers(app)

    @app.post("/items")
    async def create(item: Item) -> None:
        if raised:
            raise raised

    return app


async def post(app: FastAPI, **request):
    transport = ASGITransport(app, raise_app_exceptions=False)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        return await client.post("/items", **request)


@pytest.mark.parametrize(
    ("error", "status", "code"),
    [
        (errors.UnauthorizedError(), 401, "UNAUTHORIZED"),
        (errors.InvalidCredentialsError(), 401, "INVALID_CREDENTIALS"),
        (errors.CsrfError(), 400, "CSRF_FAILED"),
        (errors.ForbiddenError(), 403, "FORBIDDEN"),
        (errors.NotOnDutyError(), 403, "NOT_ON_DUTY"),
        (errors.NotFoundError(), 404, "NOT_FOUND"),
        (errors.InvalidTransitionError("Completed", "Started"), 409, "INVALID_TRANSITION"),
        (errors.ConcurrencyError(), 409, "CONCURRENT_MODIFICATION"),
        (errors.InUseError(), 409, "IN_USE"),
        (HTTPException(429), 429, "RATE_LIMITED"),
    ],
)
async def test_each_error_has_its_documented_status_and_code(error, status, code):
    response = await post(build_app(error), json={"title": "x"})
    assert (response.status_code, response.json()["code"]) == (status, code)
    assert response.headers["content-type"] == "application/problem+json"


async def test_invalid_transition_says_from_and_to():
    error = errors.InvalidTransitionError("Completed", "Started")
    body = (await post(build_app(error), json={"title": "x"})).json()
    assert (body["from"], body["to"]) == ("Completed", "Started")


async def test_invalid_input_is_400_with_the_field_name():
    response = await post(build_app(), json={})
    assert response.status_code == 400
    assert response.json()["code"] == "VALIDATION_FAILED"
    assert "title" in response.json()["errors"]


async def test_broken_json_is_reported_against_the_body():
    headers = {"Content-Type": "application/json"}
    response = await post(build_app(), content="{", headers=headers)
    assert list(response.json()["errors"]) == ["body"]


async def test_unexpected_error_does_not_leak_details():
    response = await post(build_app(RuntimeError("secret detail")), json={"title": "x"})
    assert response.status_code == 500
    assert response.json()["code"] == "INTERNAL_ERROR"
    assert "secret detail" not in response.text
    assert "Traceback" not in response.text
