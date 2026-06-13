import json
from collections.abc import AsyncIterator

from aiokafka import AIOKafkaConsumer, ConsumerRecord

from app.core.config import get_settings


async def create_consumer(topics: list[str], group_id: str | None = None) -> AIOKafkaConsumer:
    settings = get_settings()
    consumer = AIOKafkaConsumer(
        *topics,
        bootstrap_servers=settings.kafka_bootstrap_servers,
        group_id=group_id or settings.kafka_consumer_group_id,
        value_deserializer=lambda v: json.loads(v.decode("utf-8")),
        auto_offset_reset="earliest",
        enable_auto_commit=False,  # 수동 커밋 — 처리 성공 후 커밋
        max_poll_interval_ms=300_000,
    )
    await consumer.start()
    return consumer


async def iter_messages(consumer: AIOKafkaConsumer) -> AsyncIterator[ConsumerRecord]:
    try:
        async for msg in consumer:
            yield msg
    finally:
        await consumer.stop()
