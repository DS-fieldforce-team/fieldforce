"""Request and response models for site endpoints."""

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.repositories.base import Site


class SiteIn(BaseModel):
    """Fields accepted when creating or updating a site."""

    model_config = ConfigDict(
        extra="forbid",
        populate_by_name=True,
        json_schema_extra={
            "examples": [
                {
                    "customerId": 1,
                    "name": "Main Plant",
                    "address": "1 Main Road, Lahore",
                    "latitude": 31.47,
                    "longitude": 74.41,
                }
            ]
        },
    )

    customer_id: int = Field(alias="customerId", gt=0)
    name: str = Field(min_length=1, max_length=160)
    address: str = Field(min_length=1, max_length=255)
    latitude: float = Field(ge=-90, le=90)
    longitude: float = Field(ge=-180, le=180)

    @field_validator("name", "address")
    @classmethod
    def strip_required_text(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("This field cannot be blank.")
        return value


class SiteOut(BaseModel):
    """Site fields returned by list and write endpoints."""

    model_config = ConfigDict(populate_by_name=True, from_attributes=True)

    id: int
    customer_id: int = Field(serialization_alias="customerId")
    name: str
    address: str
    latitude: float
    longitude: float


class SiteListOut(BaseModel):
    """A page of matching sites."""

    model_config = ConfigDict(populate_by_name=True)

    items: list[SiteOut]
    page: int
    page_size: int = Field(serialization_alias="pageSize")
    total_count: int = Field(serialization_alias="totalCount")


def site_out(site: Site) -> SiteOut:
    """Convert repository site data to its public response model."""
    return SiteOut.model_validate(site)
