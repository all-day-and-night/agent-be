from app.core.cache.redis_manager import get_redis_client
from app.core.config import get_settings


async def xadd_chunk(job_id: str, chunk: str) -> None:
    settings = get_settings()
    await get_redis_client(settings.redis_stream_db).xadd(
        f"stream:llm:{job_id}", {"type": "chunk", "data": chunk}
    )


async def xadd_done(job_id: str) -> None:
    settings = get_settings()
    client = get_redis_client(settings.redis_stream_db)
    await client.xadd(f"stream:llm:{job_id}", {"type": "end"})
    await client.expire(f"stream:llm:{job_id}", settings.stream_chunk_ttl_seconds)


async def xadd_error(job_id: str, error: str) -> None:
    settings = get_settings()
    client = get_redis_client(settings.redis_stream_db)
    await client.xadd(f"stream:llm:{job_id}", {"type": "error", "data": error})
    await client.expire(f"stream:llm:{job_id}", settings.stream_chunk_ttl_seconds)
