import logging

from fastapi import APIRouter, Response, status

from app.db.engine import ping_database

router = APIRouter(prefix="/health", tags=["health"])
logger = logging.getLogger(__name__)


@router.get("", summary="Liveness")
async def health() -> dict[str, str]:
    """The process is up."""
    return {"status": "ok"}


@router.get("/ready", summary="Readiness: the database answers", responses={503: {}})
async def ready(response: Response) -> dict[str, str]:
    """The process can reach MySQL."""
    try:
        await ping_database()
    except Exception:
        logger.exception("Database is not reachable")
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
        return {"status": "unavailable"}
    return {"status": "ok"}
