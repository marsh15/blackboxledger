import logging
import time
import uuid
from collections.abc import Callable, Iterator
from datetime import datetime, timezone

import httpx

from app.core.config import get_settings
from app.schemas.chat import ProviderRead
from app.schemas.ingestion import InferenceLogIn
from app.sdk.providers.openai_provider import OpenAIProvider
from app.sdk.providers.openrouter_provider import OpenRouterProvider
from app.services.tokens import messages_to_preview

logger = logging.getLogger(__name__)


class InferenceCancelled(Exception):
    pass


class TracedLLM:
    def __init__(self):
        self.settings = get_settings()
        self.providers = {
            "openrouter": OpenRouterProvider(),
            "openai": OpenAIProvider(),
        }

    def available_providers(self) -> list[ProviderRead]:
        enabled = {
            "openrouter": bool(self.settings.openrouter_api_key) or self.settings.allow_mock_llm,
            "openai": bool(self.settings.openai_api_key),
        }
        definitions = [
            ("openrouter", "OpenRouter Free", self.settings.openrouter_model),
            ("openai", "OpenAI", self.settings.openai_model),
        ]
        return [
            ProviderRead(
                id=provider_id,
                label=label,
                model=model,
                enabled=enabled[provider_id],
                is_default=provider_id == self.settings.default_provider,
            )
            for provider_id, label, model in definitions
        ]

    def resolve_request(self, provider: str | None, model: str | None) -> tuple[str, str]:
        provider_id = provider or self.settings.default_provider
        provider_by_id = {item.id: item for item in self.available_providers()}
        selected = provider_by_id.get(provider_id)
        if selected is None:
            raise ValueError(f"Unsupported provider: {provider_id}")
        if not selected.enabled:
            raise RuntimeError(f"Provider is not configured: {provider_id}")
        if model is not None and model != selected.model:
            raise ValueError(f"Model is not approved for {provider_id}: {model}")
        return selected.id, selected.model

    def stream_chat(
        self,
        *,
        provider: str,
        model: str,
        messages: list[dict[str, str]],
        conversation_id,
        temperature: float,
        max_tokens: int,
        request_id=None,
        is_cancelled: Callable[[], bool] | None = None,
    ) -> Iterator[tuple[str, dict | None]]:
        request_id = request_id or uuid.uuid4()
        started_at = datetime.now(timezone.utc)
        started_perf = time.perf_counter()
        output_parts: list[str] = []
        provider_metadata: dict = {}
        input_tokens = None
        output_tokens = None
        total_tokens = None
        status = "success"
        error_type = None
        error_message = None

        try:
            if is_cancelled and is_cancelled():
                raise InferenceCancelled("Conversation was cancelled")
            llm_provider = self.providers[provider]
            for chunk in llm_provider.stream_chat(
                messages=messages,
                model=model,
                temperature=temperature,
                max_tokens=max_tokens,
            ):
                if is_cancelled and is_cancelled():
                    raise InferenceCancelled("Conversation was cancelled")
                if chunk.is_final:
                    input_tokens = chunk.input_tokens
                    output_tokens = chunk.output_tokens
                    total_tokens = chunk.total_tokens
                    provider_metadata.update(chunk.metadata or {})
                    continue
                output_parts.append(chunk.content)
                yield chunk.content, {"request_id": str(request_id)}
            if is_cancelled and is_cancelled():
                raise InferenceCancelled("Conversation was cancelled")
        except InferenceCancelled:
            status = "cancelled"
            raise
        except GeneratorExit:
            status = "cancelled"
            raise
        except Exception as exc:
            status = "timeout" if "timeout" in exc.__class__.__name__.lower() else "error"
            error_type = exc.__class__.__name__
            error_message = str(exc)
            raise
        finally:
            completed_at = datetime.now(timezone.utc)
            latency_ms = int((time.perf_counter() - started_perf) * 1000)
            output_text = "".join(output_parts)
            metadata = {
                "streaming_used": True,
                "temperature": temperature,
                "max_tokens": max_tokens,
                **provider_metadata,
            }
            telemetry = InferenceLogIn(
                request_id=request_id,
                conversation_id=conversation_id,
                provider=provider,
                model=model,
                status=status,
                latency_ms=latency_ms,
                input_tokens=input_tokens,
                output_tokens=output_tokens,
                total_tokens=total_tokens,
                input_preview=messages_to_preview(messages, self.settings.telemetry_preview_chars),
                output_preview=output_text[: self.settings.telemetry_preview_chars],
                error_type=error_type,
                error_message=error_message,
                started_at=started_at,
                completed_at=completed_at,
                metadata=metadata,
            )
            self._send_telemetry(telemetry)

    def _send_telemetry(self, telemetry: InferenceLogIn) -> None:
        error: Exception | None = None
        for _attempt in range(2):
            try:
                with httpx.Client(timeout=2.0) as client:
                    response = client.post(
                        self.settings.ingestion_url,
                        json=telemetry.model_dump(mode="json"),
                        headers={"X-Ingestion-Key": self.settings.ingestion_api_key},
                    )
                    response.raise_for_status()
                    return
            except Exception as exc:
                error = exc
        logger.warning("Unable to deliver telemetry request_id=%s: %s", telemetry.request_id, error)
