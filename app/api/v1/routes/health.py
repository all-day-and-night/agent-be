from fastapi import APIRouter

from app.core.cache.redis_manager import ping_redis
from app.schemas.llm import HealthResponse

router = APIRouter()


async def _ping_kafka() -> bool:
    try:
        from aiokafka.admin import AIOKafkaAdminClient
        from app.core.config import get_settings

        settings = get_settings()
        admin = AIOKafkaAdminClient(bootstrap_servers=settings.kafka_bootstrap_servers)
        await admin.start()
        await admin.close()
        return True
    except Exception:
        return False


@router.get("/health", response_model=HealthResponse, tags=["health"])
async def health_check() -> HealthResponse:
    redis_ok = await ping_redis()
    kafka_ok = await _ping_kafka()

    status = "ok" if redis_ok and kafka_ok else "degraded"
    return HealthResponse(status=status, redis=redis_ok, kafka=kafka_ok)
