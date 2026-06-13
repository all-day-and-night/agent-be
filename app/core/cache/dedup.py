from app.core.cache.redis_manager import get_dedup_redis

_DEDUP_TTL = 300  # 5분 내 동일 request_id 재진입 차단
_KEY_PREFIX = "dedup:"


async def is_duplicate(request_id: str) -> bool:
    """Redis SET NX로 idempotency key 확인. 이미 처리 중이면 True를 반환."""
    client = get_dedup_redis()
    key = f"{_KEY_PREFIX}{request_id}"
    # SET key 1 NX EX ttl — 키가 없을 때만 세팅 (atomic)
    result = await client.set(key, "1", nx=True, ex=_DEDUP_TTL)
    return result is None  # None == 키가 이미 존재 == 중복


async def mark_complete(request_id: str) -> None:
    """처리 완료 후 dedup 키 삭제 (다음 정상 요청 허용)."""
    client = get_dedup_redis()
    await client.delete(f"{_KEY_PREFIX}{request_id}")
