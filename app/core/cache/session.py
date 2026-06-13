from langchain_community.chat_message_histories import RedisChatMessageHistory

from app.core.config import get_settings


def get_chat_history(session_id: str) -> RedisChatMessageHistory:
    """세션별 대화 히스토리 저장소 반환. TTL은 캐시 TTL 설정을 따른다."""
    settings = get_settings()
    return RedisChatMessageHistory(
        session_id=session_id,
        url=settings.redis_url_for_db(settings.redis_session_db),
        ttl=settings.cache_ttl_seconds,
        key_prefix="chat_history:",
    )


async def clear_session(session_id: str) -> None:
    history = get_chat_history(session_id)
    await history.aclear()
