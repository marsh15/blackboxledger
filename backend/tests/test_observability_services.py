import json
import uuid
from datetime import datetime, timedelta, timezone

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.core.database import Base
from app.models.conversation import Conversation
from app.models.inference_log import InferenceLog
from app.schemas.ingestion import InferenceLogIn
from app.services.conversation_service import ConversationService
from app.services.ingestion_service import IngestionService
from app.services.metrics_service import MetricsService


@pytest.fixture
def db():
    engine = create_engine(
        "sqlite+pysqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    with Session(engine) as session:
        yield session


def make_log(
    *,
    when: datetime,
    status: str = "success",
    provider: str = "openai",
    model: str = "gpt-4.1-mini",
    latency: int = 100,
    tokens: int = 50,
    conversation_id=None,
    request_id=None,
):
    return InferenceLog(
        request_id=request_id or uuid.uuid4(),
        conversation_id=conversation_id,
        provider=provider,
        model=model,
        status=status,
        latency_ms=latency,
        input_tokens=20,
        output_tokens=30,
        total_tokens=tokens,
        started_at=when,
        completed_at=when + timedelta(milliseconds=latency),
        created_at=when,
        log_metadata={},
    )


def test_rollups_latency_buckets_and_provider_breakdown(db):
    now = datetime.now(timezone.utc)
    db.add_all(
        [
            make_log(when=now - timedelta(hours=1), latency=100, tokens=60),
            make_log(when=now - timedelta(hours=1, minutes=10), latency=300, tokens=90),
            make_log(
                when=now - timedelta(hours=2),
                status="error",
                provider="openrouter",
                model="openrouter/free",
                latency=200,
                tokens=30,
            ),
            make_log(when=now - timedelta(hours=25), latency=400, tokens=40),
        ]
    )
    db.commit()

    service = MetricsService(db)
    summary = service.summary(24, now=now)
    assert summary.total_requests == 3
    assert summary.success_rate == pytest.approx(2 / 3)
    assert summary.error_rate == pytest.approx(1 / 3)
    assert summary.avg_latency_ms == 200
    assert summary.p95_latency_ms == 300
    assert summary.previous_total_requests == 1
    assert summary.previous_avg_latency_ms == 400

    buckets = service.latency_buckets(24)
    assert any(bucket.avg_latency_ms == 200 and bucket.p95_latency_ms == 300 for bucket in buckets)

    providers = service.provider_breakdown(24)
    assert providers[0].provider == "openai"
    assert providers[0].requests == 2
    assert providers[0].avg_tokens == 75
    assert providers[1].error_rate == 1


def test_log_filters_and_message_telemetry_enrichment(db):
    now = datetime.now(timezone.utc) - timedelta(minutes=1)
    conversation = Conversation(title="Correlation check")
    db.add(conversation)
    db.commit()
    db.refresh(conversation)

    request_id = uuid.uuid4()
    service = ConversationService(db)
    service.add_message(conversation.id, "user", "observe this")
    service.add_message(conversation.id, "assistant", "done", request_id=request_id)
    service.add_message(conversation.id, "assistant", "historical")
    db.add(
        make_log(
            when=now,
            status="success",
            provider="openai",
            conversation_id=conversation.id,
            request_id=request_id,
            latency=342,
            tokens=307,
        )
    )
    db.add(make_log(when=now, status="error", provider="other", model="bad-model"))
    db.commit()

    logs = MetricsService(db).recent_logs(status="success", search=str(request_id)[:8])
    assert len(logs) == 1
    assert logs[0].request_id == request_id
    assert MetricsService(db).recent_logs(search="bad-model")[0].status == "error"

    messages = service.get_conversation_messages(conversation.id)
    correlated = next(message for message in messages if message["request_id"] == request_id)
    assert correlated["total_tokens"] == 307
    assert correlated["latency_ms"] == 342
    historical = next(message for message in messages if message["content"] == "historical")
    assert historical["latency_ms"] is None


def test_ingestion_records_which_fields_were_redacted():
    captured = []

    class FakeRedis:
        def xadd(self, _stream, fields):
            captured.append(json.loads(fields["payload"]))
            return "1-0"

    service = IngestionService()
    service.redis = FakeRedis()
    payload = InferenceLogIn(
        request_id=uuid.uuid4(),
        provider="openai",
        model="gpt-4.1-mini",
        status="success",
        input_preview="Contact person@example.com",
        output_preview="No secrets here",
        started_at=datetime.now(timezone.utc),
        metadata={"streaming_used": True},
    )

    service.enqueue(payload)

    assert "[REDACTED_EMAIL]" in captured[0]["input_preview"]
    assert captured[0]["metadata"]["redacted_fields"] == ["input_preview"]
    assert captured[0]["metadata"]["streaming_used"] is True
