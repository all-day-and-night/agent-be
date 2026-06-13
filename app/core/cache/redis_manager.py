from functools import lru_cache

import redis.asyncio as aioredis

from app.core.config import get_settings


@lru_cache(maxsize=8)
def _get_pool(db: int) -> aioredis.ConnectionPool:
    settings = get_settings()
    url = settings.redis_url_for_db(db)
    return aioredis.ConnectionPool.from_url(
        url,
        max_connections=settings.redis_max_connections,
        decode_responses=True,
    )


def get_redis_client(db: int | None = None) -> aioredis.Redis:
    settings = get_settings()
    target_db = db if db is not None else settings.redis_cache_db
    return aioredis.Redis(connection_pool=_get_pool(target_db))


def get_session_redis() -> aioredis.Redis:
    return get_redis_client(get_settings().redis_session_db)


def get_dedup_redis() -> aioredis.Redis:
    return get_redis_client(get_settings().redis_dedup_db)


def get_rate_limit_redis() -> aioredis.Redis:
    return get_redis_client(get_settings().redis_rate_limit_db)


async def ping_redis() -> bool:
    try:
        client = get_redis_client()
        return await client.ping()
    except Exception:
        return False
