import uuid
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Index, Integer, JSON, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base


class InferenceLog(Base):
    __tablename__ = "inference_logs"
    __table_args__ = (
        UniqueConstraint("request_id", name="uq_inference_logs_request_id"),
        CheckConstraint(
            "status IN ('success', 'error', 'timeout', 'cancelled')",
            name="ck_inference_logs_status",
        ),
        CheckConstraint("latency_ms IS NULL OR latency_ms >= 0", name="ck_inference_logs_latency"),
        CheckConstraint(
            "input_tokens IS NULL OR input_tokens >= 0", name="ck_inference_logs_input_tokens"
        ),
        CheckConstraint(
            "output_tokens IS NULL OR output_tokens >= 0", name="ck_inference_logs_output_tokens"
        ),
        CheckConstraint(
            "total_tokens IS NULL OR total_tokens >= 0", name="ck_inference_logs_total_tokens"
        ),
        Index("ix_inference_logs_provider_model", "provider", "model"),
        Index("ix_inference_logs_created_at", "created_at"),
        Index("ix_inference_logs_status", "status"),
        Index("ix_inference_logs_conversation_id", "conversation_id"),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    request_id: Mapped[uuid.UUID] = mapped_column(nullable=False)
    conversation_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("conversations.id", ondelete="SET NULL"), nullable=True
    )
    provider: Mapped[str] = mapped_column(String(64))
    model: Mapped[str] = mapped_column(String(128))
    status: Mapped[str] = mapped_column(String(32))
    latency_ms: Mapped[int | None] = mapped_column(Integer, nullable=True)
    input_tokens: Mapped[int | None] = mapped_column(Integer, nullable=True)
    output_tokens: Mapped[int | None] = mapped_column(Integer, nullable=True)
    total_tokens: Mapped[int | None] = mapped_column(Integer, nullable=True)
    input_preview: Mapped[str | None] = mapped_column(Text, nullable=True)
    output_preview: Mapped[str | None] = mapped_column(Text, nullable=True)
    error_type: Mapped[str | None] = mapped_column(String(128), nullable=True)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc)
    )
    log_metadata: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
