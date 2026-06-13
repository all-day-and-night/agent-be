from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from prometheus_client import make_asgi_app
from slowapi import _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded
from slowapi.middleware import SlowAPIMiddleware

from app.api.v1.middleware.rate_limit import limiter
from app.api.v1.routes import chat, health, llm
from app.core.cache.semantic_cache import init_semantic_cache
from app.core.config import get_settings
from app.core.messaging.kafka_producer import stop_producer
from app.utils.logging import configure_logging
from app.utils.tracing import configure_tracing


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = get_settings()
    configure_logging(settings.log_level)

    # LangChain 전역 시맨틱 캐시 초기화
    if settings.openai_api_key:
        init_semantic_cache()

    # OpenTelemetry 트레이싱 설정
    configure_tracing(app, settings.otel_service_name, settings.otel_exporter_otlp_endpoint)

    yield

    # Graceful shutdown
    await stop_producer()


def create_app() -> FastAPI:
    settings = get_settings()

    app = FastAPI(
        title="Agent BE",
        description="LangChain 기반 AI 서비스 백엔드",
        version="0.1.0",
        docs_url="/docs" if not settings.is_production else None,
        redoc_url="/redoc" if not settings.is_production else None,
        lifespan=lifespan,
    )

    # Rate limiter
    app.state.limiter = limiter
    app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)
    app.add_middleware(SlowAPIMiddleware)

    # CORS
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"] if not settings.is_production else [],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # Routes
    app.include_router(health.router, prefix="/v1")
    app.include_router(chat.router, prefix="/v1")
    app.include_router(llm.router, prefix="/v1")

    # Prometheus metrics endpoint
    metrics_app = make_asgi_app()
    app.mount("/metrics", metrics_app)

    return app


app = create_app()
