"""Redaction before persist. Stdlib only; always on."""

from __future__ import annotations

import re

# Common credential-shaped substrings (synthetic tests use sk-test-... patterns).
_PATTERNS: tuple[tuple[re.Pattern[str], str], ...] = (
    (re.compile(r"\bsk-[A-Za-z0-9][A-Za-z0-9-]{10,}\b"), "sk-[REDACTED]"),
    (re.compile(r"\bghp_[A-Za-z0-9]{20,}\b"), "ghp_[REDACTED]"),
    (re.compile(r"\bxai-[A-Za-z0-9]{8,}\b"), "xai-[REDACTED]"),
    (re.compile(r"\bBearer\s+[A-Za-z0-9._-]{8,}\b", re.IGNORECASE), "Bearer [REDACTED]"),
)


def redact(text: str) -> str:
    """Return text with credential-shaped substrings removed."""
    out = text
    for pattern, replacement in _PATTERNS:
        out = pattern.sub(replacement, out)
    return out
