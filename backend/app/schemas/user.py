from pydantic import BaseModel, ConfigDict, Field

from app.domain.enums import Role


class UserOut(BaseModel):
    """What the API returns for a user. No password hash, ever."""

    model_config = ConfigDict(populate_by_name=True, from_attributes=True)

    id: int
    full_name: str = Field(serialization_alias="fullName")
    email: str
    role: Role
