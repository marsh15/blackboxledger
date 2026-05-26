def estimate_tokens(text: str | None) -> int | None:
    if not text:
        return None
    return max(1, len(text.split()) + len(text) // 20)


def messages_to_preview(messages: list[dict[str, str]], limit: int) -> str:
    joined = "\n".join(f"{message['role']}: {message['content']}" for message in messages)
    return joined[:limit]
