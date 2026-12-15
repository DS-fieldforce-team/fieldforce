from functools import lru_cache
from typing import Literal

from pydantic import SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

from app.domain.enums import Role

PLACEHOLDER_SECRET = "replace-with-at-least-32-random-characters"  # noqa: S105 - the value we reject


class Settings(BaseSettings):
    """All configuration comes from environment variables (technical-design §13)."""

    model_config = SettingsConfigDict(env_file="../.env", extra="ignore", env_ignore_empty=True)

    database_url: SecretStr
    jwt_secret: SecretStr
    jwt_issuer: str = "fieldforce"
    jwt_audience: str = "fieldforce"
    jwt_expiry_hours: int = 8
    cookie_secure: bool = True
    uploads_path: str = "/data/uploads"
    ping_retention_days: int = 30
    duty_autoclose_hours: int = 12
    app_env: Literal["development", "production"] = "production"  # unset means safe
    dev_fake_role: Role | None = None

    @field_validator("jwt_secret")
    @classmethod
    def strong_secret(cls, value: SecretStr) -> SecretStr:
        """Refuse a short or placeholder signing key."""
        secret = value.get_secret_value()
        if len(secret.encode()) < 32 or secret == PLACEHOLDER_SECRET:
            raise ValueError("JWT_SECRET is missing or too weak")
        return value

    @model_validator(mode="after")
    def no_fake_role_in_production(self) -> "Settings":
        """The dev login stub must never reach production."""
        if self.app_env == "production" and self.dev_fake_role is not None:
            raise ValueError("DEV_FAKE_ROLE must not be set when APP_ENV=production")
        return self


@lru_cache
def get_settings() -> Settings:
    """Load the settings once."""
    return Settings()
