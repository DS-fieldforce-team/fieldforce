import os

os.environ["DATABASE_URL"] = "mysql+asyncmy://test:test@127.0.0.1:1/test"
os.environ["JWT_SECRET"] = "test-only-secret-that-is-long-enough-123456"
os.environ["APP_ENV"] = "development"
os.environ.pop("DEV_FAKE_ROLE", None)
