from dataclasses import dataclass, field
from datetime import UTC, datetime

from app.services.ping_retention_service import PingRetentionService

NOW = datetime(2026, 12, 18, 12, 0, tzinfo=UTC)


@dataclass
class FakePingRetentionRepository:
    """Holds `old_pings` deletable rows and records every call."""

    old_pings: int
    calls: list[tuple[datetime, int]] = field(default_factory=list)

    async def delete_pings_before(self, cutoff: datetime, limit: int) -> int:
        self.calls.append((cutoff, limit))
        deleted = min(limit, self.old_pings)
        self.old_pings -= deleted
        return deleted


def service(pings: FakePingRetentionRepository, batch_size: int = 100) -> PingRetentionService:
    return PingRetentionService(pings, retention_days=30, batch_size=batch_size, now=lambda: NOW)


async def test_the_cutoff_is_the_retention_period_before_now_in_naive_utc() -> None:
    pings = FakePingRetentionRepository(old_pings=0)

    await service(pings).delete_old_pings()

    assert pings.calls == [(datetime(2026, 11, 18, 12, 0), 100)]


async def test_old_pings_are_deleted_in_batches_until_none_are_left() -> None:
    pings = FakePingRetentionRepository(old_pings=250)

    total = await service(pings).delete_old_pings()

    assert total == 250
    assert pings.old_pings == 0
    assert [limit for _, limit in pings.calls] == [100, 100, 100]


async def test_a_run_ends_after_one_batch_when_there_is_little_to_delete() -> None:
    pings = FakePingRetentionRepository(old_pings=5)

    total = await service(pings).delete_old_pings()

    assert total == 5
    assert len(pings.calls) == 1


async def test_a_full_last_batch_is_followed_by_one_more_that_finds_nothing() -> None:
    pings = FakePingRetentionRepository(old_pings=200)

    total = await service(pings).delete_old_pings()

    assert total == 200
    assert len(pings.calls) == 3


async def test_nothing_to_delete_deletes_nothing() -> None:
    pings = FakePingRetentionRepository(old_pings=0)

    assert await service(pings).delete_old_pings() == 0
