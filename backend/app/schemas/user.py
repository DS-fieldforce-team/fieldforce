import re

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.domain.enums import Role


class UserOut(BaseModel):
    """Public identity fields shared by auth and user-management responses."""

    model_config = ConfigDict(populate_by_name=True, from_attributes=True)

    id: int
    full_name: str = Field(serialization_alias="fullName")
    email: str
    role: Role


class MeOut(UserOut):
    """The logged-in user, plus whether they must replace a password an administrator set."""

    must_change_password: bool = Field(serialization_alias="mustChangePassword")


class UserManagementOut(UserOut):
    """Additional account state shown only to administrators."""

    is_active: bool = Field(serialization_alias="isActive")


class UserCreateIn(BaseModel):
    """Fields an administrator may set when creating a user."""

    model_config = ConfigDict(
        extra="forbid",
        populate_by_name=True,
        json_schema_extra={
            "examples": [
                {
                    "fullName": "Usman Worker",
                    "email": "usman@fieldforce.test",
                    "password": "Example-Password1",
                    "role": "FieldStaff",
                }
            ]
        },
    )

    full_name: str = Field(alias="fullName", min_length=1, max_length=120)
    email: str = Field(min_length=3, max_length=254)
    password: str = Field(min_length=8, max_length=72)
    role: Role

    @field_validator("full_name")
    @classmethod
    def strip_full_name(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Full name cannot be blank.")
        return value

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: str) -> str:
        value = value.strip().lower()
        if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", value):
            raise ValueError("Enter a valid email address.")
        return value

    @field_validator("password")
    @classmethod
    def validate_password_bytes(cls, value: str) -> str:
        if len(value.encode()) > 72:
            raise ValueError("Password must be at most 72 bytes.")
        return value


class UserUpdateIn(BaseModel):
    """Fields an administrator may change on an existing user."""

    model_config = ConfigDict(
        extra="forbid",
        populate_by_name=True,
        json_schema_extra={
            "examples": [
                {
                    "fullName": "Usman Worker",
                    "email": "usman@fieldforce.test",
                    "role": "FieldStaff",
                    "isActive": True,
                }
            ]
        },
    )

    full_name: str = Field(alias="fullName", min_length=1, max_length=120)
    email: str = Field(min_length=3, max_length=254)
    role: Role
    is_active: bool = Field(alias="isActive")

    @field_validator("full_name")
    @classmethod
    def strip_full_name(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Full name cannot be blank.")
        return value

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: str) -> str:
        value = value.strip().lower()
        if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", value):
            raise ValueError("Enter a valid email address.")
        return value


class ResetPasswordIn(BaseModel):
    """A new password supplied by an administrator."""

    model_config = ConfigDict(
        extra="forbid",
        json_schema_extra={"examples": [{"newPassword": "New-Example-Password2"}]},
    )

    new_password: str = Field(alias="newPassword", min_length=8, max_length=72)

    @field_validator("new_password")
    @classmethod
    def validate_password_bytes(cls, value: str) -> str:
        if len(value.encode()) > 72:
            raise ValueError("Password must be at most 72 bytes.")
        return value


class UserListOut(BaseModel):
    """A page of users matching the requested filters."""

    model_config = ConfigDict(populate_by_name=True)

    items: list[UserManagementOut]
    page: int
    page_size: int = Field(serialization_alias="pageSize")
    total_count: int = Field(serialization_alias="totalCount")
