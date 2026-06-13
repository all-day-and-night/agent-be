from fastapi import APIRouter, HTTPException, Request
from sse_starlette.sse import EventSourceResponse

from app.api.v1.middleware.rate_limit import limiter
from app.chains.chat_chain import chat_invoke, chat_stream
from app.core.cache.dedup import is_duplicate, mark_complete
from app.core.cache.redis_manager import get_redis_client
from app.core.config import LLMProvider
from app.core.messaging.kafka_producer import publish_llm_request
from app.core.messaging.stream_consumer import iter_job_stream
from app.schemas.chat import (
    AsyncChatRequest,
    AsyncChatResponse,
    ChatRequest,
    ChatResponse,
    JobStatusResponse,
)
from app.utils.streaming import sse_generator

router = APIRouter()


@router.post("/chat/completions", response_model=ChatResponse, tags=["chat"])
@limiter.limit("30/minute")
async def chat_completions(request: Request, body: ChatRequest) -> ChatResponse:
    """동기 채팅 — LangChain 시맨틱 캐시 적용."""
    result = await chat_invoke(
        session_id=body.session_id,
        user_input=body.input,
        provider=LLMProvider(body.provider),
    )
    return ChatResponse(session_id=body.session_id, result=result, provider=body.provider)


@router.post("/chat/stream/direct", tags=["chat"])
@limiter.limit("20/minute")
async def chat_stream_direct(request: Request, body: ChatRequest) -> EventSourceResponse:
    """동기 스트리밍 채팅 — SSE로 토큰 단위 전송."""
    stream = chat_stream(
        session_id=body.session_id,
        user_input=body.input,
        provider=LLMProvider(body.provider),
    )
    return EventSourceResponse(sse_generator(stream))


@router.post("/chat/async", response_model=AsyncChatResponse, tags=["chat"])
@limiter.limit("60/minute")
async def chat_async(request: Request, body: AsyncChatRequest) -> AsyncChatResponse:
    """비동기 채팅 — Kafka 큐에 발행 후 job_id 즉시 반환."""
    # 중복 요청 차단
    if await is_duplicate(body.job_id):
        raise HTTPException(status_code=409, detail=f"Duplicate request: {body.job_id}")

    await publish_llm_request(
        {
            "job_id": body.job_id,
            "session_id": body.session_id,
            "input": body.input,
            "provider": body.provider,
            "retry_count": 0,
        }
    )
    return AsyncChatResponse(job_id=body.job_id, session_id=body.session_id)


@router.get("/chat/stream/{job_id}", tags=["chat"])
async def chat_stream_result(job_id: str) -> EventSourceResponse:
    """Redis Streams에서 LLM 청크를 실시간으로 SSE 전달."""

    async def _stream():
        async for fields in iter_job_stream(job_id):
            match fields.get("type"):
                case "chunk":
                    yield {"data": fields["data"]}
                case "end":
                    await mark_complete(job_id)
                    return
                case "error":
                    yield {"event": "error", "data": fields.get("data", "")}
                    return
                case "timeout":
                    yield {"event": "timeout", "data": "Request timed out"}

    return EventSourceResponse(_stream())


@router.get("/chat/job/{job_id}", response_model=JobStatusResponse, tags=["chat"])
async def get_job_status(job_id: str) -> JobStatusResponse:
    """비동기 작업 결과 폴링 엔드포인트 (SSE 미지원 클라이언트용)."""
    client = get_redis_client()

    result = await client.get(f"llm:result:{job_id}")
    if result:
        return JobStatusResponse(job_id=job_id, status="completed", result=result)

    error = await client.get(f"llm:error:{job_id}")
    if error:
        return JobStatusResponse(job_id=job_id, status="failed", error=error)

    return JobStatusResponse(job_id=job_id, status="processing")
