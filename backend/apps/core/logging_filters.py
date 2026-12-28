"""Logging filters that redact secrets, tokens, passwords, OTPs, and emails."""
import logging
import re

_PATTERNS = [
    (re.compile(r"(?i)(authorization['\"]?\s*[:=]\s*['\"]?bearer\s+)[A-Za-z0-9\-._~+/]+=*"), r"\1[REDACTED]"),
    (re.compile(r"(?i)(bearer\s+)[A-Za-z0-9\-._~+/]{12,}=*"), r"\1[REDACTED]"),
    (
        re.compile(
            r"(?i)\b(password|passwd|secret|secret_key|api_key|token|access_token|refresh_token|"
            r"otp|otp_code|authorization|fcm_token|stripe_signature)\b(\s*[:=]\s*['\"]?)([^'\",\s}&]+)"
        ),
        r"\1\2[REDACTED]",
    ),
    (re.compile(r"\b([A-Za-z0-9._%+\-])([A-Za-z0-9._%+\-]*)(@[A-Za-z0-9.\-]+\.[A-Za-z]{2,})\b"), r"\1***\3"),
]


def redact_text(value: str) -> str:
    if not isinstance(value, str):
        return value
    text = value
    for rx, repl in _PATTERNS:
        text = rx.sub(repl, text)
    return text


class SensitiveDataFilter(logging.Filter):
    """Scrubs passwords, tokens, OTPs, API keys, and emails from log records."""

    def filter(self, record: logging.LogRecord) -> bool:
        try:
            rendered = record.getMessage()
            redacted = redact_text(rendered)
            if redacted != rendered:
                record.msg = redacted
                record.args = ()
        except Exception:
            pass
        return True
