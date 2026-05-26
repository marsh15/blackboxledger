from collections.abc import Iterator
from dataclasses import dataclass
from typing import Any


@dataclass
class StreamChunk:
    content: str
    input_tokens: int | None = None
    output_tokens: int | None = None
    total_tokens: int | None = None
    is_final: bool = False
    metadata: dict[str, Any] | None = None


class BaseLLMProvider:
    provider_name = "base"

    def stream_chat(
        self,
        messages: list[dict[str, str]],
        model: str,
        temperature: float,
        max_tokens: int,
    ) -> Iterator[StreamChunk]:
        raise NotImplementedError
