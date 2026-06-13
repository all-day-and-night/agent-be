from functools import lru_cache

from langchain_core.language_models import BaseChatModel

from app.core.config import LLMProvider, Settings, get_settings
from app.core.llm.providers.bedrock_provider import create_bedrock_llm
from app.core.llm.providers.eks_provider import create_eks_llm
from app.core.llm.providers.local_provider import create_local_llm
from app.core.llm.providers.openai_provider import create_openai_llm


class LLMFactory:
    """LLM 공급자 인스턴스를 생성하는 팩토리."""

    _creators = {
        LLMProvider.OPENAI: create_openai_llm,
        LLMProvider.BEDROCK: create_bedrock_llm,
        LLMProvider.LOCAL: create_local_llm,
        LLMProvider.EKS: create_eks_llm,
    }

    @classmethod
    def create(
        cls,
        provider: LLMProvider,
        settings: Settings | None = None,
        **kwargs,
    ) -> BaseChatModel:
        if settings is None:
            settings = get_settings()

        creator = cls._creators.get(provider)
        if creator is None:
            raise ValueError(f"Unknown LLM provider: {provider}")

        return creator(settings, **kwargs)

    @classmethod
    def create_with_retry(
        cls,
        provider: LLMProvider,
        settings: Settings | None = None,
        stop_after_attempt: int = 4,
        **kwargs,
    ) -> BaseChatModel:
        """with_retry()가 적용된 LangChain Runnable을 반환한다."""
        import openai
        from botocore.exceptions import ClientError

        llm = cls.create(provider, settings, **kwargs)

        retry_exceptions: tuple = (
            openai.RateLimitError,
            openai.APIConnectionError,
            openai.APITimeoutError,
            openai.InternalServerError,
            ClientError,
        )

        return llm.with_retry(
            retry_if_exception_type=retry_exceptions,
            wait_exponential_jitter=True,
            stop_after_attempt=stop_after_attempt,
        )


@lru_cache(maxsize=8)
def get_llm(provider: LLMProvider, streaming: bool = True) -> BaseChatModel:
    """캐시된 LLM 인스턴스 반환 (동일 설정은 재사용)."""
    return LLMFactory.create_with_retry(provider, streaming=streaming)
