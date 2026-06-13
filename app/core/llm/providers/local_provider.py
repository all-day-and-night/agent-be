import httpx
from langchain_ollama import ChatOllama
from tenacity import retry, retry_if_exception_type, stop_after_attempt, wait_exponential

from app.core.config import Settings


def create_local_llm(settings: Settings, **kwargs) -> ChatOllama:
    return ChatOllama(
        base_url=settings.ollama_base_url,
        model=kwargs.get("model", settings.ollama_model),
        temperature=kwargs.get("temperature", 0.7),
        num_predict=kwargs.get("max_tokens", 2048),
    )


local_retry = retry(
    retry=retry_if_exception_type(
        (httpx.ConnectError, httpx.TimeoutException, httpx.RemoteProtocolError)
    ),
    wait=wait_exponential(multiplier=1, min=1, max=30),
    stop=stop_after_attempt(3),
    reraise=True,
)
