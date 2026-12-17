"""Request and response models for customer endpoints."""

import re

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.repositories.base import Customer


class CustomerIn(BaseModel):
    """Fields accepted when creating or updating a customer."""

    model_config = ConfigDict(
        extra="forbid",
        populate_by_name=True,
        json_schema_extra={
            "examples": [
                {
                    "name": "Nishat Mills",
                    "contactName": "Ahmed Khan",
                    "phone": "+920000000000",
                    "email": "operations@example.test",
                }
            ]
        },
    )

    name: str = Field(min_length=1, max_length=160)
    contact_name: str = Field(alias="contactName", min_length=1, max_length=120)
    phone: str = Field(min_length=1, max_length=30)
    email: str = Field(min_length=3, max_length=254)

    @field_validator("name", "contact_name", "phone")
    @classmethod
    def strip_required_text(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("This field cannot be blank.")
        return value

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: str) -> str:
        value = value.strip().lower()
        if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", value):
            raise ValueError("Enter a valid email address.")
        return value


class CustomerSiteOut(BaseModel):
    """Site summary included in customer detail."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    address: str
    latitude: float
    longitude: float


class CustomerOut(BaseModel):
    """Customer fields returned by list and write endpoints."""

    model_config = ConfigDict(populate_by_name=True, from_attributes=True)

    id: int
    name: str
    contact_name: str = Field(serialization_alias="contactName")
    phone: str
    email: str


class CustomerDetailOut(CustomerOut):
    """Customer with its sites."""

    sites: list[CustomerSiteOut]


class CustomerListOut(BaseModel):
    """A page of matching customers."""

    model_config = ConfigDict(populate_by_name=True)

    items: list[CustomerOut]
    page: int
    page_size: int = Field(serialization_alias="pageSize")
    total_count: int = Field(serialization_alias="totalCount")


def customer_detail(customer: Customer) -> CustomerDetailOut:
    """Convert repository customer data to its public detail response."""
    return CustomerDetailOut(
        id=customer.id,
        name=customer.name,
        contact_name=customer.contact_name,
        phone=customer.phone,
        email=customer.email,
        sites=[CustomerSiteOut.model_validate(site) for site in customer.sites or []],
    )
