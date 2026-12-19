import logging
from typing import Any

import pytest
from fastapi import FastAPI

from app import main
from app.core.config import Settings
from app.workers import scheduler as workers
from app.workers.scheduler import build_scheduler

SECRET = "test-only-secret-that-is-long-enough-123456"


def test_the_scheduler_has_both_jobs_with_the_configured_intervals() -> None:
    settings = Settings(
        jwt_secret=SECRET,
        duty_autoclose_interval_minutes=7,
        ping_retention_interval_hours=6,
    )

    scheduler = build_scheduler(settings)  # built, never started
    jobs = {job.id: job for job in scheduler.get_jobs()}

    assert not scheduler.running
    assert set(jobs) == {"close_stale_duty_sessions", "delete_old_pings"}
    assert jobs["close_stale_duty_sessions"].trigger.interval.total_seconds() == 7 * 60
    assert jobs["delete_old_pings"].trigger.interval.total_seconds() == 6 * 3600
    assert all(job.max_instances == 1 for job in jobs.values())


async def test_a_finished_job_logs_how_many_rows_it_changed(
    caplog: pytest.LogCaptureFixture,
) -> None:
    async def work() -> int:
        return 4

    with caplog.at_level(logging.INFO, logger=workers.logger.name):
        await workers._run_logged("demo_job", work)

    assert "demo_job finished: 4 rows" in caplog.text


async def test_a_failing_job_is_logged_and_does_not_raise(
    caplog: pytest.LogCaptureFixture,
) -> None:
    async def work() -> int:
        raise RuntimeError("database down")

    await workers._run_logged("demo_job", work)

    assert "demo_job failed" in caplog.text
    assert "database down" in caplog.text


async def test_the_lifespan_starts_and_stops_the_scheduler(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    events: list[str] = []

    class FakeScheduler:
        def start(self) -> None:
            events.append("start")

        def shutdown(self, wait: bool) -> None:
            events.append(f"shutdown wait={wait}")

    monkeypatch.setattr(main, "build_scheduler", lambda settings: FakeScheduler())
    lifespan: Any = main.lifespan(FastAPI())

    async with lifespan:
        assert events == ["start"]

    assert events == ["start", "shutdown wait=False"]
