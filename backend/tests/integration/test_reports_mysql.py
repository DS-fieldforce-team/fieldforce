from io import BytesIO
from pathlib import Path
from uuid import uuid4

import pytest
from fastapi import UploadFile
from sqlalchemy import text

from app.db.engine import get_engine
from app.domain.enums import Role
from app.repositories.base import CurrentUser
from app.repositories.sql_customers import SqlCustomerRepository
from app.repositories.sql_reports import SqlReports
from app.services.report_service import LocalFileStorage, ReportService
from tests.security.test_reports import png


@pytest.mark.integration
@pytest.mark.asyncio(loop_scope="session")
async def test_d1_search_treats_sql_punctuation_as_customer_name(mysql_database: str) -> None:
    async with get_engine().connect() as conn:
        customers = SqlCustomerRepository(conn)
        for needle in ["O'Connor -- /* example */", "FieldForce'; SELECT 'literal"]:
            assert await customers.list_customers(needle, 20, 0) == ([], 0)


@pytest.mark.integration
@pytest.mark.asyncio(loop_scope="session")
async def test_report_and_photo_survive_retry(mysql_database: str, tmp_path: Path) -> None:
    async with get_engine().connect() as conn:
        worker = await conn.scalar(
            text("SELECT id FROM users WHERE email=:email"), {"email": "usman@fieldforce.test"}
        )
        result = await conn.execute(
            text("""
            INSERT INTO jobs(title,description,site_id,job_date,window_start,window_end,
                priority,status,assigned_to)
            SELECT 'Report test','Test',id,CURRENT_DATE,'09:00','10:00','High','Started',:worker
            FROM sites ORDER BY id LIMIT 1
        """),
            {"worker": worker},
        )
        job = result.lastrowid
        service = ReportService(SqlReports(conn), LocalFileStorage(tmp_path))
        user = CurrentUser(
            id=worker, role=Role.FIELD_STAFF, full_name="Worker", email="a@example.test"
        )
        key = uuid4()
        photo = UploadFile(BytesIO(png()))
        signature = UploadFile(BytesIO(png()))
        try:
            report, created = await service.submit(user, job, "Done", key, [photo], signature)
            assert created
            assert (await service.submit(user, job, "Done", key, [photo], signature)) == (
                report,
                False,
            )
            assert len(report.photos) == 1
            for url in [report.photos[0].url, report.signature_url]:
                assert (await service.file(user, url.split("/")[-1])).suffix == ".png"
        finally:
            await conn.execute(text("DELETE FROM job_reports WHERE job_id=:job"), {"job": job})
            await conn.execute(text("DELETE FROM jobs WHERE id=:job"), {"job": job})
            await conn.commit()
