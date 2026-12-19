from datetime import UTC
from uuid import UUID

from pydantic import BaseModel
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncConnection

from app.domain.enums import JobStatus
from app.domain.exceptions import IdempotencyKeyReusedError, NotFoundError
from app.schemas.report import PhotoOut, ReportOut

LOCK = text("SELECT assigned_to,status FROM jobs WHERE id=:job FOR UPDATE")
REPORT = text("""
 SELECT r.id,r.notes,r.submitted_at,r.client_request_id,j.assigned_to,p.id AS photo
 FROM job_reports r JOIN jobs j ON j.id=r.job_id
 JOIN job_report_photos p ON p.report_id=r.id
 WHERE r.job_id=:job ORDER BY p.id
""")
EXISTING = text("SELECT client_request_id FROM job_reports WHERE job_id=:job FOR UPDATE")
INSERT = text("""
 INSERT INTO job_reports (job_id,notes,signature_path,client_request_id)
 VALUES (:job,:notes,:signature,:request)
""")
PHOTOS = text("INSERT INTO job_report_photos (report_id,file_path) VALUES (:report,:path)")
PHOTO = text("""
 SELECT j.assigned_to,p.file_path AS path FROM job_report_photos p
 JOIN job_reports r ON r.id=p.report_id JOIN jobs j ON j.id=r.job_id WHERE p.id=:id
""")
SIGNATURE = text("""
 SELECT j.assigned_to,r.signature_path AS path FROM job_reports r
 JOIN jobs j ON j.id=r.job_id WHERE r.id=:id
""")


class JobOwner(BaseModel):
    assigned_to: int | None
    status: JobStatus


class StoredFile(BaseModel):
    assigned_to: int | None
    path: str


class StoredReport(BaseModel):
    assigned_to: int | None
    report: ReportOut


class SqlReports:
    def __init__(self, conn: AsyncConnection) -> None:
        self.conn = conn

    async def lock(self, job: int) -> JobOwner:
        """Serialize reports with changes to the job."""
        row = (await self.conn.execute(LOCK, {"job": job})).mappings().first()
        if not row:
            raise NotFoundError()
        return JobOwner.model_validate(row)

    async def release(self) -> None:
        """Release the job lock and stale read snapshot before replay."""
        await self.conn.commit()

    async def existing(self, job: int) -> str | None:
        """Check the latest committed request after locking the job."""
        key = await self.conn.scalar(EXISTING, {"job": job})
        return str(key) if key else None

    async def get(self, job: int) -> StoredReport:
        """Load report and ordered photo references with one join."""
        rows = (await self.conn.execute(REPORT, {"job": job})).all()
        if not rows:
            raise NotFoundError()
        first = rows[0]
        return StoredReport(
            assigned_to=first.assigned_to,
            report=ReportOut(
                notes=first.notes,
                photos=[PhotoOut(id=r.photo, url=f"/api/files/{r.photo}") for r in rows],
                signature_url=f"/api/files/signature-{first.id}",
                submitted_at=first.submitted_at.replace(tzinfo=UTC),
            ),
        )

    async def file(self, file_id: int, signature: bool) -> StoredFile:
        """Resolve a file reference without accepting client paths."""
        row = (
            (await self.conn.execute(SIGNATURE if signature else PHOTO, {"id": file_id}))
            .mappings()
            .first()
        )
        if not row:
            raise NotFoundError()
        return StoredFile.model_validate(row)

    async def insert(self, job: int, notes: str, key: UUID, paths: list[str]) -> None:
        """Write the report and all its photos atomically."""
        try:
            result = await self.conn.execute(
                INSERT, {"job": job, "notes": notes, "signature": paths[-1], "request": str(key)}
            )
            await self.conn.execute(
                PHOTOS, [{"report": result.lastrowid, "path": p} for p in paths[:-1]]
            )
            await self.conn.commit()
        except IntegrityError as exc:
            await self.conn.rollback()
            if exc.orig and exc.orig.args[0] == 1062:
                raise IdempotencyKeyReusedError() from exc
            raise
