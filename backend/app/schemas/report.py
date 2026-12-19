from datetime import datetime

from pydantic import BaseModel, Field


class PhotoOut(BaseModel):
    id: int
    url: str


class ReportOut(BaseModel):
    notes: str
    photos: list[PhotoOut]
    signature_url: str = Field(serialization_alias="signatureUrl")
    submitted_at: datetime = Field(serialization_alias="submittedAt")
