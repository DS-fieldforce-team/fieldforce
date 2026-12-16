from fastapi import FastAPI

from app.api.routes import auth, customers, dev_auth, health, jobs, sites, users
from app.core.config import get_settings
from app.core.errors import register_error_handlers
from app.core.rate_limit import limiter


def create_app() -> FastAPI:
    """Build the API."""
    settings = get_settings()  # fail fast on missing or unsafe configuration
    app = FastAPI(
        title="FieldForce API",
        version="0.1.0",
        docs_url="/swagger",
        openapi_url="/swagger/openapi.json",
        redoc_url=None,
    )
    app.state.limiter = limiter
    register_error_handlers(app)
    app.include_router(health.router, prefix="/api")
    app.include_router(auth.router, prefix="/api")
    app.include_router(customers.router, prefix="/api")
    app.include_router(sites.router, prefix="/api")
    app.include_router(jobs.router, prefix="/api")
    app.include_router(users.router, prefix="/api")
    if settings.app_env == "development":
        app.include_router(dev_auth.router, prefix="/api")
    return app


app = create_app()
