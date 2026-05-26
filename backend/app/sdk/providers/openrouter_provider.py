import time
from collections.abc import Iterator

from openai import OpenAI

from app.core.config import get_settings
from app.sdk.providers.base import BaseLLMProvider, StreamChunk
from app.services.tokens import estimate_tokens


class OpenRouterProvider(BaseLLMProvider):
    provider_name = "openrouter"

    def __init__(self):
        self.settings = get_settings()
        self.client = (
            OpenAI(
                api_key=self.settings.openrouter_api_key,
                base_url="https://openrouter.ai/api/v1",
                default_headers={"X-Title": self.settings.app_name},
            )
            if self.settings.openrouter_api_key
            else None
        )

    def stream_chat(
        self,
        messages: list[dict[str, str]],
        model: str,
        temperature: float,
        max_tokens: int,
    ) -> Iterator[StreamChunk]:
        if not self.client:
            if not self.settings.allow_mock_llm:
                raise RuntimeError("OPENROUTER_API_KEY is required for OpenRouter requests")
            text = (
                "Mock OpenRouter Free response: set OPENROUTER_API_KEY for real free-model routing. "
                "Blackbox Ledger still records telemetry for this request."
            )
            for word in text.split(" "):
                time.sleep(0.03)
                yield StreamChunk(content=f"{word} ")
            input_tokens = sum(estimate_tokens(message["content"]) or 0 for message in messages)
            output_tokens = estimate_tokens(text)
            yield StreamChunk(
                content="",
                input_tokens=input_tokens,
                output_tokens=output_tokens,
                total_tokens=input_tokens + (output_tokens or 0),
                is_final=True,
                metadata={"routed_model": "development/mock-openrouter-free"},
            )
            return

        routed_model = None
        stream = self.client.chat.completions.create(
            model=model,
            messages=messages,
            temperature=temperature,
            max_tokens=max_tokens,
            stream=True,
            stream_options={"include_usage": True},
            timeout=self.settings.llm_timeout_seconds,
        )
        for chunk in stream:
            routed_model = getattr(chunk, "model", None) or routed_model
            usage = getattr(chunk, "usage", None)
            if usage:
                yield StreamChunk(
                    content="",
                    input_tokens=getattr(usage, "prompt_tokens", None),
                    output_tokens=getattr(usage, "completion_tokens", None),
                    total_tokens=getattr(usage, "total_tokens", None),
                    is_final=True,
                    metadata={"routed_model": routed_model} if routed_model else None,
                )
                continue
            choice = chunk.choices[0] if chunk.choices else None
            delta = choice.delta.content if choice and choice.delta else None
            if delta:
                yield StreamChunk(content=delta)
