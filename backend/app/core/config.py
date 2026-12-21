from functools import lru_cache
from typing import Literal

from pydantic import Field, SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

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
    app_version: str = "dev"  # set at deploy time from the git tag (deploy/ff.sh)
    ping_retention_days: int = Field(default=30, gt=0)
    duty_autoclose_hours: int = Field(default=12, gt=0)
    duty_autoclose_interval_minutes: int = Field(default=5, gt=0)
    ping_retention_interval_hours: int = Field(default=24, gt=0)
    ping_retention_batch_size: int = Field(default=1000, gt=0)
    app_env: Literal["development", "production"] = "production"  # unset means safe

    @field_validator("jwt_secret")
    @classmethod
    def strong_secret(cls, value: SecretStr) -> SecretStr:
        """Refuse a short or placeholder signing key."""
        secret = value.get_secret_value()
        if len(secret.encode()) < 32 or secret == PLACEHOLDER_SECRET:
            raise ValueError("JWT_SECRET is missing or too weak")
        return value


@lru_cache
def get_settings() -> Settings:
    """Load the settings once."""
    return Settings()
