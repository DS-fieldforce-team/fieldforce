import asyncio
from io import BytesIO
from pathlib import Path
from unittest.mock import AsyncMock
from uuid import uuid4

import pytest
from httpx import ASGITransport, AsyncClient
from PIL import Image

from app.api.deps import get_current_user
from app.api.routes.reports import get_reports
from app.domain.enums import JobStatus, Role
from app.main import create_app
from app.repositories.base import CurrentUser
from app.repositories.sql_reports import JobOwner, SqlReports, StoredReport
from app.schemas.report import ReportOut
from app.services.report_service import LocalFileStorage, ReportService


def png() -> bytes:
    stream = BytesIO()
    Image.new("RGB", (2, 2)).save(stream, "PNG")
    return stream.getvalue()


@pytest.fixture
def reports(tmp_path: Path) -> tuple[AsyncClient, AsyncMock]:
    application = create_app()
    repo = AsyncMock(spec=SqlReports)
    repo.conn = AsyncMock()
    repo.lock.return_value = JobOwner(assigned_to=7, status=JobStatus.STARTED)
    repo.existing.return_value = None
    repo.get.return_value = StoredReport(
        assigned_to=7,
        report=ReportOut.model_validate(
            {
                "notes": "Done",
                "photos": [],
                "signature_url": "/api/files/signature-1",
                "submitted_at": "2026-12-19T00:00:00Z",
            }
        ),
    )
    application.dependency_overrides[get_current_user] = lambda: CurrentUser(
        id=7, role=Role.FIELD_STAFF, email="a@example.test", full_name="Field"
    )
    application.dependency_overrides[get_reports] = lambda: ReportService(
        repo, LocalFileStorage(tmp_path)
    )
    return AsyncClient(transport=ASGITransport(application), base_url="https://test"), repo


async def test_report_retry_returns_original_without_more_files(reports, tmp_path: Path) -> None:
    client, repo = reports
    key = str(uuid4())
    data = {"clientRequestId": key, "notes": "Done"}
    files = {"photos[]": ("site.png", png()), "signature": ("sig.png", png())}
    async with client:
        first = await client.post("/api/jobs/1/report", data=data, files=files)
        assert first.status_code == 201, first.text
        repo.existing.return_value = key
        again = await client.post("/api/jobs/1/report", data=data, files=files)
    assert again.status_code == 200 and first.json() == again.json()
    repo.insert.assert_awaited_once()
    assert len(await asyncio.to_thread(lambda: list(tmp_path.rglob("*.png")))) == 2


async def test_invalid_signature_discards_staged_photos(reports, tmp_path: Path) -> None:
    client, repo = reports
    async with client:
        response = await client.post(
            "/api/jobs/1/report",
            data={"clientRequestId": str(uuid4()), "notes": "Done"},
            files={"photos[]": ("site.png", png()), "signature": ("sig.png", b"broken")},
        )
    assert response.status_code == 400
    repo.insert.assert_not_awaited()
    assert not await asyncio.to_thread(lambda: list(tmp_path.rglob("*.png")))
