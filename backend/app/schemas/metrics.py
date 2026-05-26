from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict


class MetricsSummary(BaseModel):
    total_requests: int
    success_count: int
    error_count: int
    cancelled_count: int
    error_rate: float
    success_rate: float
    avg_latency_ms: float | None
    p95_latency_ms: float | None
    total_tokens: int
    previous_total_requests: int
    previous_success_rate: float | None
    previous_error_rate: float | None
    previous_avg_latency_ms: float | None
    previous_p95_latency_ms: float | None


class TimeBucket(BaseModel):
    bucket: str
    count: int


class LatencyBucket(BaseModel):
    bucket: str
    avg_latency_ms: float | None
    p95_latency_ms: float | None


class ProviderModelBreakdown(BaseModel):
    provider: str
    model: str
    requests: int
    avg_latency_ms: float | None
    error_rate: float
    avg_tokens: float | None


class InferenceLogRead(BaseModel):
    id: UUID
    request_id: UUID
    conversation_id: UUID | None
    provider: str
    model: str
    status: str
    latency_ms: int | None
    input_tokens: int | None
    output_tokens: int | None
    total_tokens: int | None
    input_preview: str | None
    output_preview: str | None
    error_type: str | None
    error_message: str | None
    started_at: datetime
    completed_at: datetime | None
    created_at: datetime
    log_metadata: dict | None

    model_config = ConfigDict(from_attributes=True)
