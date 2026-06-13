import logging

from langchain_community.cache import RedisSemanticCache
from langchain_core.globals import set_llm_cache
from langchain_openai import OpenAIEmbeddings

from app.core.config import get_settings

logger = logging.getLogger(__name__)

_cache_initialized = False


def init_semantic_cache() -> None:
    """앱 시작 시 1회 호출. LangChain 전역 LLM 캐시를 Redis Semantic Cache로 설정.
    OpenAI 키가 없거나 quota 초과 시 캐시 없이 동작한다."""
    global _cache_initialized
    if _cache_initialized:
        return

    settings = get_settings()
    try:
        embeddings = OpenAIEmbeddings(
            api_key=settings.openai_api_key,
            model=settings.embedding_model,
        )
        # 실제 연결 가능한지 빠르게 확인
        embeddings.embed_query("ping")
        cache = RedisSemanticCache(
            redis_url=settings.redis_url_for_db(settings.redis_cache_db),
            embedding=embeddings,
            score_threshold=0.2,
        )
        set_llm_cache(cache)
        logger.info("Semantic cache initialized with OpenAI embeddings.")
    except Exception as e:
        logger.warning("Semantic cache disabled: %s", e)

    _cache_initialized = True
