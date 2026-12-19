from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Any

from fastapi import FastAPI
from fastapi.openapi.utils import get_openapi

from app.api.routes import (
    auth,
    customers,
    dashboard,
    dev_auth,
    duty,
    health,
    jobs,
    locations,
    reports,
    sites,
    users,
)
from app.core.config import get_settings
from app.core.errors import register_error_handlers
from app.core.logging import CorrelationIdMiddleware, configure_logging
from app.core.rate_limit import limiter
from app.schemas.problem_details import ProblemDetails
from app.workers.scheduler import build_scheduler

OPENAPI_TAGS = [
    {"name": "auth", "description": "Login, logout, and the current session."},
    {"name": "auth (development only)", "description": "Development-only Swagger token helper."},
    {"name": "users", "description": "Administrator user management."},
    {"name": "customers", "description": "Customer records."},
    {"name": "sites", "description": "Customer sites."},
    {"name": "jobs", "description": "Job planning, field actions, and status history."},
    {"name": "dashboard", "description": "Planner dashboard counters and attention list."},
    {"name": "health", "description": "Process liveness and dependency readiness."},
]


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    """Run the background jobs (duty auto-close, ping retention) while the API is up."""
    scheduler = build_scheduler(get_settings())
    scheduler.start()
    try:
        yield
    finally:
        scheduler.shutdown(wait=False)


def create_app() -> FastAPI:
    """Build the API."""
    settings = get_settings()  # fail fast on missing or unsafe configuration
    configure_logging(settings.app_env)
    app = FastAPI(
        lifespan=lifespan,
        title="FieldForce API",
        version="0.1.0",
        description=(
            "FieldForce REST API. Protected endpoints accept the ff_access cookie or a "
            "Bearer token. Errors use the documented ProblemDetails response model."
        ),
        openapi_tags=OPENAPI_TAGS,
        docs_url="/swagger",
        openapi_url="/swagger/openapi.json",
        redoc_url=None,
    )
    app.state.limiter = limiter
    register_error_handlers(app)
    app.add_middleware(CorrelationIdMiddleware)
    app.include_router(health.router, prefix="/api")
    app.include_router(auth.router, prefix="/api")
    app.include_router(customers.router, prefix="/api")
    app.include_router(sites.router, prefix="/api")
    app.include_router(jobs.router, prefix="/api")
    app.include_router(reports.router, prefix="/api")
    app.include_router(duty.router, prefix="/api")
    app.include_router(locations.router, prefix="/api")
    app.include_router(users.router, prefix="/api")
    app.include_router(dashboard.router, prefix="/api")
    if settings.app_env == "development":
        app.include_router(dev_auth.router, prefix="/api")

    def custom_openapi() -> dict[str, Any]:
        """Publish the actual validation and ProblemDetails error response shapes."""
        if app.openapi_schema is not None:
            return app.openapi_schema

        schema = get_openapi(
            title=app.title,
            version=app.version,
            description=app.description,
            tags=app.openapi_tags,
            routes=app.routes,
        )
        components = schema.setdefault("components", {}).setdefault("schemas", {})
        components["ProblemDetails"] = ProblemDetails.model_json_schema()

        for path_item in schema.get("paths", {}).values():
            for operation in path_item.values():
                if not isinstance(operation, dict) or "responses" not in operation:
                    continue
                responses = operation["responses"]
                generated_validation = responses.get("422")
                if (
                    generated_validation is not None
                    and generated_validation.get("description") == "Validation Error"
                ):
                    del responses["422"]
                    responses.setdefault("400", {"description": "Request validation failed."})
                responses.setdefault("500", {"description": "Unexpected server error."})
                for code, response in responses.items():
                    if code == "default" or (code.isdigit() and int(code) >= 400):
                        response.setdefault("description", "ProblemDetails error response.")
                        response["content"] = {
                            "application/problem+json": {
                                "schema": {"$ref": "#/components/schemas/ProblemDetails"}
                            }
                        }

        app.openapi_schema = schema
        return app.openapi_schema

    app.openapi = custom_openapi  # type: ignore[method-assign]
    return app


app = create_app()
