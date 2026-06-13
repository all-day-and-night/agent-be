"""
Kafka LLM Request Worker — 독립 프로세스로 실행.

실행: python -m app.workers.kafka_worker
"""

import asyncio
import json
import logging

from aiokafka import AIOKafkaConsumer, AIOKafkaProducer

from app.core.cache.redis_manager import get_redis_client
from app.core.config import LLMProvider, get_settings
from app.core.messaging.topics import DLQ_TOPIC, LLM_REQUEST_TOPIC, LLM_RESULT_TOPIC
from app.core.messaging.stream_producer import xadd_chunk, xadd_done, xadd_error
from app.chains.chat_chain import chat_stream

logger = logging.getLogger(__name__)

_RESULT_TTL = 3600  # Redis 결과 보관 시간 (초)


async def _publish_to_dlq(producer: AIOKafkaProducer, payload: dict, error: str) -> None:
    payload["dlq_reason"] = error
    await producer.send_and_wait(
        DLQ_TOPIC,
        value=json.dumps(payload).encode("utf-8"),
        key=payload.get("job_id", "").encode("utf-8"),
    )
    logger.error("Message moved to DLQ", extra={"job_id": payload.get("job_id"), "error": error})


async def _store_result(job_id: str, result: str) -> None:
    client = get_redis_client()
    await client.setex(f"llm:result:{job_id}", _RESULT_TTL, result)


async def _store_error(job_id: str, error: str) -> None:
    client = get_redis_client()
    await client.setex(f"llm:error:{job_id}", _RESULT_TTL, error)


async def process_message(payload: dict, producer: AIOKafkaProducer, settings) -> None:
    job_id = payload.get("job_id", "unknown")
    retry_count = payload.get("retry_count", 0)

    try:
        provider = LLMProvider(payload.get("provider", "openai"))
        chunks: list[str] = []
        async for chunk in chat_stream(
            session_id=payload["session_id"],
            user_input=payload["input"],
            provider=provider,
        ):
            await xadd_chunk(job_id, chunk)
            chunks.append(chunk)

        complete_result = "".join(chunks)
        await _store_result(job_id, complete_result)
        await xadd_done(job_id)

        # 결과 토픽 발행 (다운스트림 서비스 소비 가능)
        await producer.send_and_wait(
            LLM_RESULT_TOPIC,
            value=json.dumps({"job_id": job_id, "result": complete_result}).encode("utf-8"),
            key=job_id.encode("utf-8"),
        )
        logger.info("LLM request processed", extra={"job_id": job_id})

    except Exception as exc:
        if retry_count < settings.kafka_max_retries:
            # 재시도 — retry_count 증가 후 동일 토픽에 재발행 (지수 지연은 Celery가 처리)
            payload["retry_count"] = retry_count + 1
            await producer.send_and_wait(
                LLM_REQUEST_TOPIC,
                value=json.dumps(payload).encode("utf-8"),
                key=job_id.encode("utf-8"),
            )
            logger.warning(
                "Retrying LLM request",
                extra={"job_id": job_id, "retry_count": retry_count + 1},
            )
        else:
            await _store_error(job_id, str(exc))
            await xadd_error(job_id, str(exc))
            await _publish_to_dlq(producer, payload, str(exc))


async def run_worker() -> None:
    settings = get_settings()

    consumer = AIOKafkaConsumer(
        LLM_REQUEST_TOPIC,
        bootstrap_servers=settings.kafka_bootstrap_servers,
        group_id=settings.kafka_consumer_group_id,
        value_deserializer=lambda v: json.loads(v.decode("utf-8")),
        auto_offset_reset="earliest",
        enable_auto_commit=False,
    )

    producer = AIOKafkaProducer(
        bootstrap_servers=settings.kafka_bootstrap_servers,
        value_serializer=lambda v: v if isinstance(v, bytes) else json.dumps(v).encode("utf-8"),
        acks="all",
        enable_idempotence=True,
    )

    await consumer.start()
    await producer.start()
    logger.info("Kafka worker started")

    try:
        async for msg in consumer:
            payload = msg.value
            await process_message(payload, producer, settings)
            await consumer.commit()
    finally:
        await consumer.stop()
        await producer.stop()
        logger.info("Kafka worker stopped")


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    asyncio.run(run_worker())
