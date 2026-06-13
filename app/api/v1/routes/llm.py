from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import StreamingResponse

from app.api.v1.middleware.rate_limit import limiter
from app.core.config import LLMProvider
from app.core.llm.circuit_breaker import BREAKERS
from app.core.llm.factory import LLMFactory
from app.schemas.llm import LLMProxyRequest
from app.utils.streaming import sse_generator

router = APIRouter()


@router.post("/llm/proxy", tags=["llm"])
@limiter.limit("60/minute")
async def llm_proxy(request: Request, body: LLMProxyRequest):
    """LLM 프록시 — 공급자를 명시적으로 선택하여 직접 호출."""
    try:
        provider = LLMProvider(body.provider)
    except ValueError:
        raise HTTPException(status_code=400, detail=f"Unknown provider: {body.provider}")

    breaker = BREAKERS.get(body.provider)
    if breaker and not breaker.closed:
        raise HTTPException(
            status_code=503,
            detail=f"Provider '{body.provider}' is temporarily unavailable (circuit open)",
        )

    kwargs = {"max_tokens": body.max_tokens, "temperature": body.temperature}
    if body.model:
        kwargs["model"] = body.model

    llm = LLMFactory.create_with_retry(provider, **kwargs)

    from langchain_core.messages import HumanMessage, SystemMessage

    messages = []
    for msg in body.messages:
        role = msg.get("role", "user")
        content = msg.get("content", "")
        if role == "system":
            messages.append(SystemMessage(content=content))
        else:
            messages.append(HumanMessage(content=content))

    if body.stream:
        async def _stream():
            async for chunk in llm.astream(messages):
                yield chunk.content

        from sse_starlette.sse import EventSourceResponse
        return EventSourceResponse(sse_generator(_stream()))

    response = await llm.ainvoke(messages)
    return {"provider": body.provider, "content": response.content}


@router.get("/llm/providers", tags=["llm"])
async def list_providers():
    """사용 가능한 LLM 공급자 및 Circuit Breaker 상태 반환."""
    return {
        provider: {
            "state": BREAKERS[provider].current_state if provider in BREAKERS else "unknown",
            "fail_counter": BREAKERS[provider].fail_counter if provider in BREAKERS else 0,
        }
        for provider in ["openai", "bedrock", "local", "eks"]
    }
