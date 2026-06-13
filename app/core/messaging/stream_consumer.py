from collections.abc import AsyncIterator

from app.core.cache.redis_manager import get_redis_client
from app.core.config import get_settings


async def iter_job_stream(job_id: str, timeout_ms: int = 60_000) -> AsyncIterator[dict]:
    """job_id 스트림에서 {"type", "data"} 순서대로 yield. end/error/timeout 수신 시 종료."""
    client = get_redis_client(get_settings().redis_stream_db)
    last_id = "0"
    elapsed = 0
    while elapsed < timeout_ms:
        messages = await client.xread(
            streams={f"stream:llm:{job_id}": last_id},
            block=min(5_000, timeout_ms - elapsed),
            count=50,
        )
        if messages:
            for _, msgs in messages:
                for msg_id, fields in msgs:
                    last_id = msg_id
                    yield fields
                    if fields.get("type") in ("end", "error"):
                        return
        elapsed += 5_000
    yield {"type": "timeout"}
