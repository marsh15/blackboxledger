from app.services.redaction_service import RedactionService


def test_redacts_common_sensitive_values():
    text = "Email santosh@example.com, phone 9876543210, key sk-abc123456789xyz"
    redacted = RedactionService().redact(text)
    assert "santosh@example.com" not in redacted
    assert "9876543210" not in redacted
    assert "sk-abc123456789xyz" not in redacted
    assert "[REDACTED_EMAIL]" in redacted
    assert "[REDACTED_PHONE]" in redacted
    assert "[REDACTED_API_KEY]" in redacted
