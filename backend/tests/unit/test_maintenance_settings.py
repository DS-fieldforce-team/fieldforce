import pytest
from pydantic import ValidationError

from app.core.config import Settings

SECRET = "test-only-secret-that-is-long-enough-123456"


def test_defaults_match_the_specification() -> None:
    settings = Settings(jwt_secret=SECRET)

    assert settings.duty_autoclose_hours == 12
    assert settings.ping_retention_days == 30
    assert settings.duty_autoclose_interval_minutes == 5
    assert settings.ping_retention_interval_hours == 24
    assert settings.ping_retention_batch_size == 1000


def test_the_environment_overrides_the_defaults(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DUTY_AUTOCLOSE_HOURS", "8")
    monkeypatch.setenv("PING_RETENTION_DAYS", "14")
    monkeypatch.setenv("DUTY_AUTOCLOSE_INTERVAL_MINUTES", "10")
    monkeypatch.setenv("PING_RETENTION_INTERVAL_HOURS", "12")
    monkeypatch.setenv("PING_RETENTION_BATCH_SIZE", "500")

    settings = Settings(jwt_secret=SECRET)

    assert settings.duty_autoclose_hours == 8
    assert settings.ping_retention_days == 14
    assert settings.duty_autoclose_interval_minutes == 10
    assert settings.ping_retention_interval_hours == 12
    assert settings.ping_retention_batch_size == 500


@pytest.mark.parametrize(
    "name",
    [
        "duty_autoclose_hours",
        "ping_retention_days",
        "duty_autoclose_interval_minutes",
        "ping_retention_interval_hours",
        "ping_retention_batch_size",
    ],
)
def test_a_zero_or_negative_value_is_refused(name: str) -> None:
    with pytest.raises(ValidationError):
        Settings(jwt_secret=SECRET, **{name: 0})
