import os

os.environ["DATABASE_URL"] = "mysql+asyncmy://test:test@127.0.0.1:1/test"
os.environ["JWT_SECRET"] = "test-only-secret-that-is-long-enough-123456"
os.environ["APP_ENV"] = "development"


import pytest  # noqa: E402 - after the environment variables above

from app.core.rate_limit import limiter  # noqa: E402


@pytest.fixture(autouse=True)
def _fresh_rate_limits():
    """Empty rate-limit counters before and after every test, so tests cannot affect each other."""
    limiter.reset()
    yield
    limiter.reset()
