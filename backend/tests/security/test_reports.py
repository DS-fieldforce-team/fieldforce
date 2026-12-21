import asyncio
from io import BytesIO
from pathlib import Path
from unittest.mock import AsyncMock
from uuid import UUID, uuid4

import pytest
from httpx import ASGITransport, AsyncClient, Response
from PIL import Image

from app.api.deps import get_current_user
from app.api.routes.reports import get_reports
from app.domain.enums import JobStatus, Role
from app.main import create_app
from app.repositories.base import CurrentUser
from app.repositories.sql_reports import JobOwner, SqlReports, StoredFile, StoredReport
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


async def upload(
    client: AsyncClient, photo: bytes, name: str = "photo.jpg", notes: str = "Done"
) -> Response:
    return await client.post(
        "/api/jobs/1/report",
        data={"clientRequestId": str(uuid4()), "notes": notes},
        files={"photos[]": (name, photo, "image/jpeg"), "signature": ("sig.png", png())},
    )


async def test_z4_other_workers_report_and_images_are_not_found(reports) -> None:
    client, repo = reports
    repo.get.return_value.assigned_to = 8
    repo.file.return_value = StoredFile(assigned_to=8, path="private.png")
    repo.lock.return_value.assigned_to = 8
    async with client:
        for path in ["jobs/1/report", "files/1", "files/signature-1"]:
            response = await client.get("/api/" + path)
            assert response.status_code == 404
            assert "private" not in response.text
        assert (await upload(client, png())).status_code == 404
    repo.insert.assert_not_awaited()


async def test_d2_renamed_text_is_not_an_image(reports) -> None:
    client, repo = reports
    async with client:
        assert (await upload(client, b"<html>Not a photo</html>")).status_code == 400
    repo.insert.assert_not_awaited()


async def test_d3_oversized_photo_is_rejected_before_persistence(reports) -> None:
    client, repo = reports
    async with client:
        assert (await upload(client, png() + bytes(6 * 1024 * 1024))).status_code == 400
    repo.insert.assert_not_awaited()


async def test_d4_client_filename_cannot_choose_storage_path(reports) -> None:
    client, repo = reports
    async with client:
        assert (await upload(client, png(), "../../app/main.py")).status_code == 201
        paths = repo.insert.await_args.args[-1]
        for relative in paths:
            path = Path(relative)
            assert not path.is_absolute() and ".." not in path.parts
            assert UUID(path.stem).version == 4
            assert path.suffix == ".png"
        repo.file.return_value = StoredFile(assigned_to=7, path=paths[0])
        photo = await client.get("/api/files/1")
        assert photo.status_code == 200 and photo.headers["content-type"] == "image/png"
        assert photo.headers["cache-control"] == "private, no-store"


async def test_d5_notes_remain_plain_data(reports) -> None:
    client, repo = reports
    notes = "<script>alert(1)</script>"
    async with client:
        response = await upload(client, png(), notes=notes)
    assert response.status_code == 201
    assert repo.insert.await_args.args[1] == notes
    assert response.headers["content-type"] == "application/json"
