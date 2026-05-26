import json
import uuid
from datetime import datetime, timedelta, timezone

import pytest
from pydantic import ValidationError

from app.api.routes.chat import sse
from app.api.routes.ingestion import require_ingestion_key
from app.core.config import get_settings
from app.schemas.ingestion import InferenceLogIn
from app.sdk.providers.base import StreamChunk
from app.sdk.traced_llm import InferenceCancelled, TracedLLM


def valid_payload(**overrides):
    values = {
        "request_id": uuid.uuid4(),
        "provider": "openrouter",
        "model": "openrouter/free",
        "status": "success",
        "latency_ms": 5,
        "started_at": datetime.now(timezone.utc),
        "completed_at": datetime.now(timezone.utc) + timedelta(milliseconds=5),
    }
    values.update(overrides)
    return values


def test_sse_serializes_uuid_request_id():
    request_id = uuid.uuid4()
    output = sse("error", {"message": "failure", "request_id": str(request_id)})
    assert json.loads(output.split("data: ", 1)[1])["request_id"] == str(request_id)


def test_telemetry_rejects_invalid_metrics_and_timestamps():
    with pytest.raises(ValidationError):
        InferenceLogIn(**valid_payload(latency_ms=-1))
    with pytest.raises(ValidationError):
        InferenceLogIn(
            **valid_payload(
                started_at=datetime.now(timezone.utc),
                completed_at=datetime.now(timezone.utc) - timedelta(seconds=1),
            )
        )
    with pytest.raises(ValidationError):
        InferenceLogIn(**valid_payload(started_at=datetime.now()))


def test_ingestion_key_is_required():
    with pytest.raises(Exception) as error:
        require_ingestion_key("wrong")
    assert getattr(error.value, "status_code", None) == 401
    require_ingestion_key(get_settings().ingestion_api_key)


def test_provider_catalog_includes_free_route_and_rejects_unknown_provider():
    llm = TracedLLM()
    providers = {provider.id: provider for provider in llm.available_providers()}
    assert providers["openrouter"].model == "openrouter/free"
    with pytest.raises(ValueError):
        llm.resolve_request("gemini", None)


def test_wrapper_logs_cancelled_inference_without_completion():
    class Provider:
        def stream_chat(self, **_kwargs):
            yield StreamChunk(content="partial ")

    checks = iter([False, True])
    captured = []
    llm = TracedLLM()
    llm.providers["openrouter"] = Provider()
    llm._send_telemetry = captured.append

    with pytest.raises(InferenceCancelled):
        list(
            llm.stream_chat(
                provider="openrouter",
                model="openrouter/free",
                messages=[{"role": "user", "content": "hello"}],
                conversation_id=None,
                temperature=0.7,
                max_tokens=10,
                is_cancelled=lambda: next(checks),
            )
        )

    assert captured[0].status == "cancelled"


def test_wrapper_captures_openrouter_routed_model_metadata():
    class Provider:
        def stream_chat(self, **_kwargs):
            yield StreamChunk(content="answer ")
            yield StreamChunk(
                content="",
                input_tokens=2,
                output_tokens=2,
                total_tokens=4,
                is_final=True,
                metadata={"routed_model": "free/example"},
            )

    captured = []
    llm = TracedLLM()
    llm.providers["openrouter"] = Provider()
    llm._send_telemetry = captured.append

    list(
        llm.stream_chat(
            provider="openrouter",
            model="openrouter/free",
            messages=[{"role": "user", "content": "hello"}],
            conversation_id=None,
            temperature=0.7,
            max_tokens=10,
        )
    )

    assert captured[0].metadata["routed_model"] == "free/example"
