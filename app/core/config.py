from enum import Enum
from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class AppEnv(str, Enum):
    DEVELOPMENT = "development"
    STAGING = "staging"
    PRODUCTION = "production"


class LLMProvider(str, Enum):
    OPENAI = "openai"
    BEDROCK = "bedrock"
    LOCAL = "local"
    EKS = "eks"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # App
    app_env: AppEnv = AppEnv.DEVELOPMENT
    app_host: str = "0.0.0.0"
    app_port: int = 8000
    log_level: str = "INFO"

    # OpenAI
    openai_api_key: str = ""
    openai_model: str = "gpt-4o"
    openai_max_tokens: int = 2048
    openai_timeout: int = 60

    # AWS Bedrock
    aws_access_key_id: str = ""
    aws_secret_access_key: str = ""
    aws_default_region: str = "us-east-1"
    bedrock_model_id: str = "anthropic.claude-3-5-sonnet-20241022-v2:0"

    # Local LLM (Ollama)
    ollama_base_url: str = "http://localhost:11434"
    ollama_model: str = "llama3.1"

    # EKS LLM
    eks_llm_base_url: str = "http://llm-service.default.svc.cluster.local:8080/v1"
    eks_llm_api_key: str = "token"
    eks_llm_model: str = "meta-llama/Meta-Llama-3.1-8B-Instruct"

    # Redis
    redis_url: str = "redis://localhost:6379/0"
    redis_cache_db: int = 0
    redis_session_db: int = 1
    redis_celery_broker_db: int = 2
    redis_celery_backend_db: int = 3
    redis_dedup_db: int = 4
    redis_rate_limit_db: int = 5
    redis_stream_db: int = 6
    redis_max_connections: int = 50
    cache_ttl_seconds: int = 3600
    stream_chunk_ttl_seconds: int = 3600

    # Kafka
    kafka_bootstrap_servers: str = "localhost:9092"
    kafka_consumer_group_id: str = "agent-be-group"
    kafka_llm_request_topic: str = "llm-requests"
    kafka_llm_result_topic: str = "llm-results"
    kafka_dlq_topic: str = "llm-requests-dlq"
    kafka_max_retries: int = 3

    # Celery
    celery_broker_url: str = "redis://localhost:6379/2"
    celery_result_backend: str = "redis://localhost:6379/3"
    celery_task_serializer: str = "json"
    celery_result_expires: int = 3600

    # Rate Limiting
    rate_limit_per_minute: int = 60
    rate_limit_burst: int = 20

    # Circuit Breaker
    circuit_breaker_fail_max: int = 5
    circuit_breaker_reset_timeout: int = 30

    # OpenTelemetry
    otel_exporter_otlp_endpoint: str = "http://localhost:4317"
    otel_service_name: str = "agent-be"

    # Embedding
    embedding_model: str = "text-embedding-3-small"

    @property
    def is_production(self) -> bool:
        return self.app_env == AppEnv.PRODUCTION

    def redis_url_for_db(self, db: int) -> str:
        base = self.redis_url.rsplit("/", 1)[0]
        return f"{base}/{db}"


@lru_cache
def get_settings() -> Settings:
    return Settings()
