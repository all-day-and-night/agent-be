import openai
from langchain_openai import ChatOpenAI
from tenacity import retry, retry_if_exception_type, stop_after_attempt, wait_exponential

from app.core.config import Settings


def create_eks_llm(settings: Settings, **kwargs) -> ChatOpenAI:
    """EKS 내 vLLM/TGI로 서빙된 LLM — OpenAI 호환 엔드포인트."""
    return ChatOpenAI(
        base_url=settings.eks_llm_base_url,
        api_key=settings.eks_llm_api_key,
        model=kwargs.get("model", settings.eks_llm_model),
        max_tokens=kwargs.get("max_tokens", 2048),
        temperature=kwargs.get("temperature", 0.7),
        streaming=kwargs.get("streaming", True),
    )


eks_retry = retry(
    retry=retry_if_exception_type(
        (
            openai.RateLimitError,
            openai.APIConnectionError,
            openai.APITimeoutError,
            openai.InternalServerError,
        )
    ),
    wait=wait_exponential(multiplier=1, min=1, max=30),
    stop=stop_after_attempt(4),
    reraise=True,
)
