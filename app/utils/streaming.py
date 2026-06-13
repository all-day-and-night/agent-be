import json
from collections.abc import AsyncIterator


async def sse_generator(stream: AsyncIterator[str]) -> AsyncIterator[str]:
    """LangChain astream 결과를 SSE 포맷으로 변환."""
    try:
        async for chunk in stream:
            data = json.dumps({"chunk": chunk})
            yield f"data: {data}\n\n"
        yield "data: [DONE]\n\n"
    except Exception as exc:
        error_data = json.dumps({"error": str(exc)})
        yield f"data: {error_data}\n\n"
