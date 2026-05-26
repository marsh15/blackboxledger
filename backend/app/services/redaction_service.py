import re


class RedactionService:
    patterns: list[tuple[re.Pattern[str], str]] = [
        (re.compile(r"\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b", re.I), "[REDACTED_EMAIL]"),
        (re.compile(r"\b(?:\+?91[-\s]?)?[6-9]\d{9}\b"), "[REDACTED_PHONE]"),
        (re.compile(r"\b(?:\+?1[-.\s]?)?\(?\d{3}\)?[-.\s]?\d{3}[-.\s]?\d{4}\b"), "[REDACTED_PHONE]"),
        (re.compile(r"\b(?:\d[ -]*?){13,19}\b"), "[REDACTED_CARD]"),
        (re.compile(r"\bsk-[A-Za-z0-9_-]{12,}\b"), "[REDACTED_API_KEY]"),
        (re.compile(r"\b(?:Bearer|Api-Key|X-API-Key)\s+[A-Za-z0-9._~+/=-]{12,}\b", re.I), "[REDACTED_SECRET]"),
    ]

    def redact(self, value: str | None) -> str | None:
        if value is None:
            return None
        redacted = value
        for pattern, replacement in self.patterns:
            redacted = pattern.sub(replacement, redacted)
        return redacted
