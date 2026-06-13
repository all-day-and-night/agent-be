# ─── Stage 1: builder ─────────────────────────────────────────────────────────
FROM python:3.11-slim AS builder

WORKDIR /build

RUN apt-get update && apt-get install -y --no-install-recommends \
    gcc libffi-dev && \
    rm -rf /var/lib/apt/lists/*

# venv를 사용하면 base image의 패키지와 격리되므로 의존성 누락 문제가 없다.
RUN python -m venv /venv
ENV PATH="/venv/bin:$PATH"

RUN pip install --upgrade pip --trusted-host pypi.org --trusted-host files.pythonhosted.org

RUN pip install --no-cache-dir \
    --trusted-host pypi.org \
    --trusted-host files.pythonhosted.org \
    fastapi uvicorn[standard] python-multipart sse-starlette \
    langchain langchain-core langchain-community langchain-openai langchain-aws langchain-ollama tiktoken \
    "redis[hiredis]" aiokafka "celery[redis]" \
    pydantic-settings python-dotenv \
    tenacity pybreaker slowapi \
    structlog prometheus-client \
    opentelemetry-sdk opentelemetry-instrumentation-fastapi \
    opentelemetry-instrumentation-httpx opentelemetry-exporter-otlp \
    httpx boto3

# ─── Stage 2: runtime ─────────────────────────────────────────────────────────
FROM python:3.11-slim AS runtime

WORKDIR /app

RUN apt-get update && apt-get install -y --no-install-recommends \
    curl && \
    rm -rf /var/lib/apt/lists/*

COPY --from=builder /venv /venv
ENV PATH="/venv/bin:$PATH"

COPY app/ ./app/

ENV PYTHONUNBUFFERED=1
ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONPATH=/app

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=10s --start-period=10s --retries=3 \
    CMD curl -f http://localhost:8000/v1/health || exit 1

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
