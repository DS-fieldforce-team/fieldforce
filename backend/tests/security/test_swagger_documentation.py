import re
from pathlib import Path

from httpx import ASGITransport, AsyncClient

from app.main import create_app


async def test_swagger_ui_and_openapi_document_are_available() -> None:
    app = create_app()
    async with AsyncClient(transport=ASGITransport(app), base_url="http://test") as client:
        page = await client.get("/swagger")
        document = await client.get("/swagger/openapi.json")

    assert page.status_code == 200
    assert "/swagger/openapi.json" in page.text
    assert document.status_code == 200
    openapi = document.json()
    assert openapi["info"]["title"] == "FieldForce API"
    assert openapi["components"]["securitySchemes"]


def test_every_api_operation_has_a_summary_and_response_model() -> None:
    paths = create_app().openapi()["paths"]
    for path, path_item in paths.items():
        for method, operation in path_item.items():
            if method not in {"get", "post", "put", "patch", "delete", "head", "options"}:
                continue
            assert operation.get("summary"), f"{method.upper()} {path} has no summary"
            for code, response in operation["responses"].items():
                if code.startswith("2") and code != "204":
                    assert response.get("content"), (
                        f"{method.upper()} {path} {code} has no response"
                    )
                    assert any(media.get("schema") for media in response["content"].values()), (
                        f"{method.upper()} {path} {code} has no response schema"
                    )


def test_error_responses_use_the_problem_details_model() -> None:
    document = create_app().openapi()
    reference = {"$ref": "#/components/schemas/ProblemDetails"}

    assert document["components"]["schemas"]["ProblemDetails"]["examples"]
    for _path, path_item in document["paths"].items():
        for method, operation in path_item.items():
            if method not in {"get", "post", "put", "patch", "delete", "head", "options"}:
                continue
            assert "500" in operation["responses"]
            for code, response in operation["responses"].items():
                if code.isdigit() and int(code) >= 400:
                    assert response["content"]["application/problem+json"]["schema"] == reference


def test_common_request_models_include_swagger_examples() -> None:
    schemas = create_app().openapi()["components"]["schemas"]
    request_models = (
        "LoginIn",
        "CustomerIn",
        "SiteIn",
        "UserCreateIn",
        "UserUpdateIn",
        "ResetPasswordIn",
        "JobIn",
        "JobUpdateIn",
        "FailJobIn",
        "StatusActionIn",
        "AssignJobIn",
        "UnassignJobIn",
    )
    for model in request_models:
        assert schemas[model]["examples"], f"{model} has no example"


def test_nginx_proxies_swagger_requests_to_the_api() -> None:
    nginx_config = Path(__file__).resolve().parents[3] / "frontend" / "nginx.conf"
    config = nginx_config.read_text(encoding="utf-8")

    assert re.search(r"location\s+/swagger\s*\{[^}]*proxy_pass\s+http://api:8000;", config, re.S)
