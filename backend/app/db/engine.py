from functools import lru_cache

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine, create_async_engine

from app.core.config import get_settings


@lru_cache
def get_engine() -> AsyncEngine:
    """The shared connection pool."""
    url = get_settings().database_url.get_secret_value()
    # MySQL 8.4 password login without TLS needs the server's public key. Safe here:
    # the database is only reachable on the private Docker network.
    return create_async_engine(
        url, pool_pre_ping=True, connect_args={"allow_public_key_retrieval": True}
    )


async def ping_database() -> None:
    """Raise if MySQL does not answer."""
    async with get_engine().connect() as conn:
        await conn.execute(text("SELECT 1"))
