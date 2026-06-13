import openai
from langchain_openai import ChatOpenAI
from tenacity import retry, retry_if_exception_type, stop_after_attempt, wait_exponential

from app.core.config import Settings


def create_openai_llm(settings: Settings, **kwargs) -> ChatOpenAI:
    return ChatOpenAI(
        api_key=settings.openai_api_key,
        model=kwargs.get("model", settings.openai_model),
        max_tokens=kwargs.get("max_tokens", settings.openai_max_tokens),
        timeout=settings.openai_timeout,
        streaming=kwargs.get("streaming", True),
        temperature=kwargs.get("temperature", 0.7),
    )


# tenacity retry decorator reusable across provider calls
openai_retry = retry(
    retry=retry_if_exception_type(
        (
            openai.RateLimitError,
            openai.APIConnectionError,
            openai.APITimeoutError,
            openai.InternalServerError,
        )
    ),
    wait=wait_exponential(multiplier=1, min=2, max=60),
    stop=stop_after_attempt(5),
    reraise=True,
)
