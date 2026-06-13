import uuid
from enum import Enum

from pydantic import BaseModel, Field


class LLMProviderEnum(str, Enum):
    OPENAI = "openai"
    BEDROCK = "bedrock"
    LOCAL = "local"
    EKS = "eks"


class ChatRequest(BaseModel):
    input: str = Field(..., min_length=1, max_length=8192)
    session_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    provider: LLMProviderEnum = LLMProviderEnum.OPENAI


class ChatResponse(BaseModel):
    session_id: str
    result: str
    provider: str


class AsyncChatRequest(ChatRequest):
    job_id: str = Field(default_factory=lambda: str(uuid.uuid4()))


class AsyncChatResponse(BaseModel):
    job_id: str
    session_id: str
    status: str = "queued"


class JobStatusResponse(BaseModel):
    job_id: str
    status: str  # queued | processing | completed | failed
    result: str | None = None
    error: str | None = None
