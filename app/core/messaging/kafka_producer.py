import json
import uuid

from aiokafka import AIOKafkaProducer

from app.core.config import get_settings
from app.core.messaging.topics import LLM_REQUEST_TOPIC

_producer: AIOKafkaProducer | None = None


async def get_producer() -> AIOKafkaProducer:
    global _producer
    if _producer is None:
        settings = get_settings()
        _producer = AIOKafkaProducer(
            bootstrap_servers=settings.kafka_bootstrap_servers,
            value_serializer=lambda v: json.dumps(v).encode("utf-8"),
            compression_type="gzip",
            acks="all",
            enable_idempotence=True,
        )
        await _producer.start()
    return _producer


async def stop_producer() -> None:
    global _producer
    if _producer is not None:
        await _producer.stop()
        _producer = None


async def publish_llm_request(payload: dict) -> str:
    """LLM 요청을 Kafka에 발행하고 job_id를 반환한다."""
    job_id = payload.get("job_id") or str(uuid.uuid4())
    payload["job_id"] = job_id

    producer = await get_producer()
    await producer.send_and_wait(
        LLM_REQUEST_TOPIC,
        value=payload,
        key=job_id.encode("utf-8"),
    )
    return job_id
