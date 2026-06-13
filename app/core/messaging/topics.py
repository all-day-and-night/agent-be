from app.core.config import get_settings

_s = get_settings()

LLM_REQUEST_TOPIC: str = _s.kafka_llm_request_topic
LLM_RESULT_TOPIC: str = _s.kafka_llm_result_topic
DLQ_TOPIC: str = _s.kafka_dlq_topic
