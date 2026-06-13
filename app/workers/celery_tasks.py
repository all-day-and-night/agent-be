import asyncio
import logging

import openai
from botocore.exceptions import ClientError

from app.workers.celery_app import celery_app

logger = logging.getLogger(__name__)


def _run_async(coro):
    """동기 Celery 태스크에서 비동기 함수를 실행하는 헬퍼."""
    return asyncio.get_event_loop().run_until_complete(coro)


@celery_app.task(
    name="app.workers.celery_tasks.process_batch_llm_request",
    bind=True,
    autoretry_for=(
        openai.RateLimitError,
        openai.APIConnectionError,
        openai.APITimeoutError,
        openai.InternalServerError,
        ClientError,
    ),
    retry_backoff=True,       # 지수 백오프: 1s, 2s, 4s, 8s, ...
    retry_backoff_max=120,    # 최대 대기 120초
    retry_jitter=True,        # ±랜덤 지터로 thundering herd 방지
    max_retries=6,
    default_retry_delay=2,
)
def process_batch_llm_request(self, payload: dict) -> dict:
    """배치 LLM 요청 처리 — Rate Limit 시 자동 지수 백오프 재시도."""
    from app.chains.chat_chain import chat_invoke
    from app.core.config import LLMProvider

    job_id = payload.get("job_id", "unknown")
    logger.info("Processing batch LLM request", extra={"job_id": job_id, "attempt": self.request.retries})

    result = _run_async(
        chat_invoke(
            session_id=payload["session_id"],
            user_input=payload["input"],
            provider=LLMProvider(payload.get("provider", "openai")),
        )
    )
    return {"job_id": job_id, "result": result}


@celery_app.task(
    name="app.workers.celery_tasks.embed_and_store_document",
    bind=True,
    autoretry_for=(
        openai.RateLimitError,
        openai.APIConnectionError,
        openai.APITimeoutError,
    ),
    retry_backoff=True,
    retry_backoff_max=60,
    retry_jitter=True,
    max_retries=4,
)
def embed_and_store_document(self, document_id: str, content: str) -> dict:
    """문서를 임베딩하여 벡터 스토어에 저장."""
    logger.info("Embedding document", extra={"document_id": document_id})
    # 실제 벡터 스토어 연동 시 여기에 구현
    return {"document_id": document_id, "status": "embedded"}


@celery_app.task(
    name="app.workers.celery_tasks.cleanup_expired_sessions",
)
def cleanup_expired_sessions() -> dict:
    """만료된 세션 키 정리 (Celery Beat로 주기적 실행)."""
    from app.core.cache.redis_manager import get_session_redis

    client = get_session_redis()

    async def _cleanup():
        pattern = "chat_history:*"
        deleted = 0
        async for key in client.scan_iter(pattern, count=100):
            ttl = await client.ttl(key)
            if ttl == -1:
                await client.expire(key, 3600)
                deleted += 1
        return deleted

    deleted = _run_async(_cleanup())
    logger.info("Session cleanup complete", extra={"deleted": deleted})
    return {"deleted": deleted}


@celery_app.task(
    name="app.workers.celery_tasks.retry_failed_llm_call",
    bind=True,
    autoretry_for=(
        openai.RateLimitError,
        openai.APIConnectionError,
        openai.APITimeoutError,
        ClientError,
    ),
    retry_backoff=True,
    retry_backoff_max=120,
    retry_jitter=True,
    max_retries=5,
)
def retry_failed_llm_call(self, job_id: str, payload: dict) -> dict:
    """DLQ에서 꺼낸 실패 메시지를 재처리."""
    logger.info("Retrying failed LLM call", extra={"job_id": job_id, "attempt": self.request.retries})
    return process_batch_llm_request.apply(args=[payload]).get()
