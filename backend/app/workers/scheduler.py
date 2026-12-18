"""Background jobs, run by an in-process APScheduler (technical-design §10)."""

import logging
from collections.abc import Awaitable, Callable
from datetime import UTC, datetime

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.interval import IntervalTrigger

from app.core.config import Settings, get_settings
from app.db.engine import get_engine
from app.repositories.sql_maintenance import SqlDutyAutoCloseRepository, SqlPingRetentionRepository
from app.services.duty_autoclose_service import DutyAutoCloseService
from app.services.ping_retention_service import PingRetentionService

logger = logging.getLogger(__name__)


async def _run_logged(name: str, work: Callable[[], Awaitable[int]]) -> None:
    """Run one job, log the count it changed, and log (never raise) a failure."""
    try:
        count = await work()
    except Exception:
        # Swallowing is deliberate: one failed run must not stop the scheduler.
        logger.exception("Background job %s failed", name)
        return
    logger.info("Background job %s finished: %d rows", name, count)


async def close_stale_duty_sessions() -> None:
    """Job: close duty sessions that outlived their deadline."""

    async def work() -> int:
        async with get_engine().connect() as conn:
            service = DutyAutoCloseService(
                SqlDutyAutoCloseRepository(conn), get_settings().duty_autoclose_hours
            )
            return await service.close_stale_sessions()

    await _run_logged("close_stale_duty_sessions", work)


async def delete_old_pings() -> None:
    """Job: delete pings older than the retention period."""

    async def work() -> int:
        settings = get_settings()
        async with get_engine().connect() as conn:
            service = PingRetentionService(
                SqlPingRetentionRepository(conn),
                settings.ping_retention_days,
                settings.ping_retention_batch_size,
            )
            return await service.delete_old_pings()

    await _run_logged("delete_old_pings", work)


def build_scheduler(settings: Settings) -> AsyncIOScheduler:
    """Create the scheduler with both jobs. The caller starts it."""
    scheduler = AsyncIOScheduler(timezone=UTC)
    # next_run_time=now: run once at startup, so an API restarted often still does its jobs.
    scheduler.add_job(
        close_stale_duty_sessions,
        IntervalTrigger(minutes=settings.duty_autoclose_interval_minutes),
        id="close_stale_duty_sessions",
        next_run_time=datetime.now(UTC),
        max_instances=1,
        coalesce=True,
    )
    scheduler.add_job(
        delete_old_pings,
        IntervalTrigger(hours=settings.ping_retention_interval_hours),
        id="delete_old_pings",
        next_run_time=datetime.now(UTC),
        max_instances=1,
        coalesce=True,
    )
    return scheduler
