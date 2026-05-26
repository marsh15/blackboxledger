from uuid import UUID

from pydantic import BaseModel, Field


class ChatRequest(BaseModel):
    conversation_id: UUID | None = None
    message: str = Field(min_length=1, max_length=12000)
    provider: str | None = None
    model: str | None = None
    temperature: float = Field(default=0.7, ge=0, le=2)
    max_tokens: int = Field(default=800, ge=1, le=4096)


class ChatResponse(BaseModel):
    conversation_id: UUID
    message: str
    request_id: str


class ProviderRead(BaseModel):
    id: str
    label: str
    model: str
    enabled: bool
    is_default: bool
