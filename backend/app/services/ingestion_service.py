import json
from datetime import datetime
from uuid import UUID

import redis
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models.inference_log import InferenceLog
from app.schemas.ingestion import InferenceLogIn
from app.services.redaction_service import RedactionService


class IngestionService:
    def __init__(self):
        self.settings = get_settings()
        self.redaction = RedactionService()
        self.redis = redis.Redis.from_url(self.settings.redis_url, decode_responses=True)

    def enqueue(self, payload: InferenceLogIn) -> str:
        normalized = payload.model_dump(mode="json")
        redacted_fields = []
        for field in ("input_preview", "output_preview", "error_message"):
            original = normalized.get(field)
            redacted = self.redaction.redact(original)
            normalized[field] = redacted
            if redacted != original:
                redacted_fields.append(field)
        metadata = dict(normalized.get("metadata") or {})
        if redacted_fields:
            metadata["redacted_fields"] = redacted_fields
        normalized["metadata"] = metadata
        return self.redis.xadd(
            self.settings.redis_ingestion_stream,
            {"payload": json.dumps(normalized)},
        )


class InferenceLogWriter:
    def __init__(self, db: Session):
        self.db = db

    def write(self, payload: dict) -> InferenceLog:
        def parse_dt(value: str | None):
            if value is None:
                return None
            return datetime.fromisoformat(value.replace("Z", "+00:00"))

        request_id = UUID(payload["request_id"])
        log = InferenceLog(
            request_id=request_id,
            conversation_id=UUID(payload["conversation_id"]) if payload.get("conversation_id") else None,
            provider=payload["provider"],
            model=payload["model"],
            status=payload["status"],
            latency_ms=payload.get("latency_ms"),
            input_tokens=payload.get("input_tokens"),
            output_tokens=payload.get("output_tokens"),
            total_tokens=payload.get("total_tokens"),
            input_preview=payload.get("input_preview"),
            output_preview=payload.get("output_preview"),
            error_type=payload.get("error_type"),
            error_message=payload.get("error_message"),
            started_at=parse_dt(payload["started_at"]),
            completed_at=parse_dt(payload.get("completed_at")),
            log_metadata=payload.get("metadata") or {},
        )
        try:
            self.db.add(log)
            self.db.commit()
            self.db.refresh(log)
            return log
        except IntegrityError:
            self.db.rollback()
            existing = self.db.query(InferenceLog).filter_by(request_id=request_id).one_or_none()
            if existing is None:
                raise
            return existing
