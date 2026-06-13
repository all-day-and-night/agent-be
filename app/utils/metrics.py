from prometheus_client import Counter, Histogram, Info

llm_request_duration = Histogram(
    "llm_request_duration_seconds",
    "LLM 요청 처리 시간",
    ["provider", "model"],
    buckets=[0.1, 0.5, 1.0, 2.0, 5.0, 10.0, 30.0, 60.0],
)

llm_retry_total = Counter(
    "llm_retry_total",
    "LLM 재시도 횟수",
    ["provider", "reason"],
)

llm_error_total = Counter(
    "llm_error_total",
    "LLM 에러 횟수",
    ["provider", "error_type"],
)

cache_hit_total = Counter(
    "cache_hit_total",
    "Redis 캐시 히트 횟수",
    ["cache_type"],
)

cache_miss_total = Counter(
    "cache_miss_total",
    "Redis 캐시 미스 횟수",
    ["cache_type"],
)

kafka_messages_published = Counter(
    "kafka_messages_published_total",
    "Kafka 발행 메시지 수",
    ["topic"],
)

kafka_messages_consumed = Counter(
    "kafka_messages_consumed_total",
    "Kafka 소비 메시지 수",
    ["topic", "status"],
)

circuit_breaker_state = Info(
    "circuit_breaker_state",
    "Circuit Breaker 상태",
)
