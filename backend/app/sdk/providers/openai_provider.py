import time
from collections.abc import Iterator

from openai import OpenAI

from app.core.config import get_settings
from app.sdk.providers.base import BaseLLMProvider, StreamChunk
from app.services.tokens import estimate_tokens


class OpenAIProvider(BaseLLMProvider):
    provider_name = "openai"

    def __init__(self):
        self.settings = get_settings()
        self.client = OpenAI(api_key=self.settings.openai_api_key) if self.settings.openai_api_key else None

    def stream_chat(
        self,
        messages: list[dict[str, str]],
        model: str,
        temperature: float,
        max_tokens: int,
    ) -> Iterator[StreamChunk]:
        if not self.client:
            if not self.settings.allow_mock_llm:
                raise RuntimeError("OPENAI_API_KEY is required for OpenAI requests")
            text = (
                "Mock OpenAI response: set OPENAI_API_KEY to call the real model. "
                "Blackbox Ledger still records telemetry for this request."
            )
            for word in text.split(" "):
                time.sleep(0.03)
                yield StreamChunk(content=f"{word} ")
            yield StreamChunk(
                content="",
                input_tokens=sum(estimate_tokens(message["content"]) or 0 for message in messages),
                output_tokens=estimate_tokens(text),
                total_tokens=(sum(estimate_tokens(message["content"]) or 0 for message in messages) + (estimate_tokens(text) or 0)),
                is_final=True,
            )
            return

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
            usage = getattr(chunk, "usage", None)
            if usage:
                yield StreamChunk(
                    content="",
                    input_tokens=getattr(usage, "prompt_tokens", None),
                    output_tokens=getattr(usage, "completion_tokens", None),
                    total_tokens=getattr(usage, "total_tokens", None),
                    is_final=True,
                )
                continue
            choice = chunk.choices[0] if chunk.choices else None
            delta = choice.delta.content if choice and choice.delta else None
            if delta:
                yield StreamChunk(content=delta)
