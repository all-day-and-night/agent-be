from collections.abc import AsyncIterator

from langchain_core.messages import BaseMessage
from langchain_core.output_parsers import StrOutputParser
from langchain_core.runnables import RunnablePassthrough

from app.chains.prompts.templates import chat_prompt
from app.core.cache.session import get_chat_history
from app.core.config import LLMProvider
from app.core.llm.factory import get_llm


def _build_chain(provider: LLMProvider):
    llm = get_llm(provider, streaming=True)
    return (
        RunnablePassthrough.assign(
            history=lambda x: _load_history(x["session_id"])
        )
        | chat_prompt
        | llm
        | StrOutputParser()
    )


def _load_history(session_id: str) -> list[BaseMessage]:
    history = get_chat_history(session_id)
    return history.messages


async def chat_invoke(
    session_id: str,
    user_input: str,
    provider: LLMProvider = LLMProvider.OPENAI,
) -> str:
    """동기 호출 — Redis 시맨틱 캐시가 적용된다."""
    chain = _build_chain(provider)
    result = await chain.ainvoke({"input": user_input, "session_id": session_id})
    await _save_turn(session_id, user_input, result)
    return result


async def chat_stream(
    session_id: str,
    user_input: str,
    provider: LLMProvider = LLMProvider.OPENAI,
) -> AsyncIterator[str]:
    """스트리밍 호출 — 청크 단위로 yield."""
    chain = _build_chain(provider)
    chunks: list[str] = []
    async for chunk in chain.astream({"input": user_input, "session_id": session_id}):
        chunks.append(chunk)
        yield chunk

    full_response = "".join(chunks)
    await _save_turn(session_id, user_input, full_response)


async def _save_turn(session_id: str, user_input: str, ai_response: str) -> None:
    import asyncio
    history = get_chat_history(session_id)
    loop = asyncio.get_event_loop()
    await loop.run_in_executor(None, history.add_user_message, user_input)
    await loop.run_in_executor(None, history.add_ai_message, ai_response)
