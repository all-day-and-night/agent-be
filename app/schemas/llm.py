from pydantic import BaseModel


class LLMProxyRequest(BaseModel):
    provider: str
    model: str | None = None
    messages: list[dict]
    max_tokens: int = 2048
    temperature: float = 0.7
    stream: bool = False


class HealthResponse(BaseModel):
    status: str
    redis: bool
    kafka: bool
    version: str = "0.1.0"
