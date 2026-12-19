import asyncio
from collections.abc import Sequence
from datetime import UTC, datetime
from io import BytesIO
from pathlib import Path
from typing import Protocol
from uuid import UUID, uuid4

from PIL import Image

from app.domain.enums import JobStatus, Role
from app.domain.exceptions import InUseError, NotFoundError, ValidationFailedError
from app.repositories.base import CurrentUser
from app.repositories.sql_reports import SqlReports
from app.schemas.report import ReportOut

MAX_BYTES = 5 * 1024 * 1024
MAX_PHOTOS = 5
MAX_PIXELS = 25000000


class Upload(Protocol):
    async def read(self, size: int = -1) -> bytes: ...


class LocalFileStorage:
    def __init__(self, root: Path) -> None:
        self.root = root

    def save(self, data: bytes, signature: bool) -> str:
        """Check actual image bytes and store only a freshly encoded image."""
        try:
            with Image.open(
                BytesIO(data), formats=["PNG"] if signature else ["JPEG", "PNG"]
            ) as image:
                if image.width * image.height > MAX_PIXELS:
                    raise ValidationFailedError("Too many pixels.")
                image.verify()
            with Image.open(BytesIO(data)) as image:
                fmt = image.format
                image.load()
                clean = image.convert("RGBA" if fmt == "PNG" else "RGB")
        except (ValueError, OSError, SyntaxError, Image.DecompressionBombError) as exc:
            raise ValidationFailedError("Invalid report image.") from exc
        extension = ".png" if fmt == "PNG" else ".jpg"
        dest = Path(datetime.now(UTC).strftime("%Y/%m")) / (uuid4().hex + extension)
        path = self.root / dest
        path.parent.mkdir(parents=True, exist_ok=True)
        try:
            clean.save(path)
        except OSError:
            path.unlink(missing_ok=True)
            raise
        return dest.as_posix()

    def discard(self, paths: list[str]) -> None:
        """Clean up staged files when a submission fails."""
        for path in paths:
            (self.root / path).unlink(missing_ok=True)

    def resolve(self, path: str) -> Path:
        """Serve existing files inside the configured upload directory only."""
        file = (self.root / path).resolve()
        if not file.is_relative_to(self.root.resolve()) or not file.is_file():
            raise NotFoundError()
        return file


class ReportService:
    def __init__(self, repo: SqlReports, storage: LocalFileStorage) -> None:
        self.repo = repo
        self.storage = storage

    @staticmethod
    def _authorize(user: CurrentUser, owner: int | None) -> None:
        if user.role == Role.FIELD_STAFF and user.id != owner:
            raise NotFoundError()

    async def get(self, user: CurrentUser, job: int) -> ReportOut:
        """Read the report only after checking job ownership."""
        stored = await self.repo.get(job)
        self._authorize(user, stored.assigned_to)
        return stored.report

    async def file(self, user: CurrentUser, key: str) -> Path:
        """Resolve a photo or signature after the same ownership check."""
        number = key.removeprefix("signature-")
        if not number.isdecimal() or len(number) > 10:
            raise NotFoundError()
        stored = await self.repo.file(int(number), number != key)
        self._authorize(user, stored.assigned_to)
        return await asyncio.to_thread(self.storage.resolve, stored.path)

    async def submit(
        self,
        user: CurrentUser,
        job: int,
        notes: str,
        key: UUID,
        photos: Sequence[Upload],
        signature: Upload,
    ) -> tuple[ReportOut, bool]:
        """Return the existing report on retry, even after completion."""
        owner = await self.repo.lock(job)
        self._authorize(user, owner.assigned_to)
        existing = await self.repo.existing(job)
        if existing == str(key):
            # Release the lock and any older authentication snapshot before reading.
            await self.repo.release()
            return await self.get(user, job), False
        if existing or owner.status != JobStatus.STARTED:
            raise InUseError("Only a started job without a report accepts a new submission.")
        if not 1 <= len(photos) <= MAX_PHOTOS or not notes.strip():
            raise ValidationFailedError("Include notes and one to five photos.")
        paths: list[str] = []
        try:
            for upload in [*photos, signature]:
                data = await upload.read(MAX_BYTES + 1)
                if len(data) > MAX_BYTES:
                    raise ValidationFailedError("Each file must be at most 5 MB.")
                paths.append(await asyncio.to_thread(self.storage.save, data, upload is signature))
            await self.repo.insert(job, notes.strip(), key, paths)
        except Exception:
            await asyncio.to_thread(self.storage.discard, paths)
            raise
        return await self.get(user, job), True
