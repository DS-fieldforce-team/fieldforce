from pathlib import Path
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, File, Form, Response, UploadFile
from fastapi.responses import FileResponse
from sqlalchemy.ext.asyncio import AsyncConnection

from app.api.deps import get_db, require_role, verify_csrf
from app.core.config import get_settings
from app.domain.enums import Role
from app.repositories.base import CurrentUser
from app.repositories.sql_reports import SqlReports
from app.schemas.report import ReportOut
from app.services.report_service import LocalFileStorage, ReportService

router = APIRouter(
    tags=["Reports"],
    dependencies=[Depends(verify_csrf)],
    responses={
        401: {"description": "Sign in required"},
        404: {"description": "Unavailable report or file"},
    },
)
reader = require_role(Role.ADMIN, Role.PLANNER, Role.FIELD_STAFF)
writer = require_role(Role.FIELD_STAFF)


def get_reports(conn: AsyncConnection = Depends(get_db)) -> ReportService:
    """Use request-scoped storage and SQL access."""
    return ReportService(SqlReports(conn), LocalFileStorage(Path(get_settings().uploads_path)))


@router.post(
    "/jobs/{job_id}/report",
    status_code=201,
    summary="Submit a field report",
    responses={
        200: {"model": ReportOut, "description": "Already submitted"},
        403: {"description": "Field staff only"},
        409: {"description": "Job cannot accept a report"},
        422: {"description": "Request ID already used"},
    },
)
async def submit_report(
    job_id: int,
    response: Response,
    notes: Annotated[str, Form(max_length=10000)],
    photos: Annotated[list[UploadFile], File(alias="photos[]", min_length=1, max_length=5)],
    signature: UploadFile,
    client_request_id: Annotated[UUID, Form(alias="clientRequestId")],
    user: CurrentUser = Depends(writer),
    service: ReportService = Depends(get_reports),
) -> ReportOut:
    """Upload up to five photos and a PNG signature for a started job."""
    report, created = await service.submit(
        user, job_id, notes, client_request_id, list(photos), signature
    )
    response.status_code = 201 if created else 200
    return report


@router.get("/jobs/{job_id}/report", summary="Read a job report")
async def report(
    job_id: int, user: CurrentUser = Depends(reader), service: ReportService = Depends(get_reports)
) -> ReportOut:
    """Return report details with authorized image URLs."""
    return await service.get(user, job_id)


@router.get(
    "/files/{file_id}",
    response_class=FileResponse,
    responses={
        200: {
            "content": {
                mime: {"schema": {"type": "string", "format": "binary"}}
                for mime in ("image/png", "image/jpeg")
            }
        }
    },
    summary="View a report image",
)
async def image(
    file_id: str, user: CurrentUser = Depends(reader), service: ReportService = Depends(get_reports)
) -> FileResponse:
    """Stream verified images without shared caching."""
    return FileResponse(
        await service.file(user, file_id),
        headers={"Cache-Control": "private, no-store", "X-Content-Type-Options": "nosniff"},
    )
