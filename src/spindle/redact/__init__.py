"""Redaction before persist. Stdlib only; always on.

This covers common credential shapes. It is not a secret scanner, so the
spindle database should still be treated as sensitive.
"""

from __future__ import annotations

import re

_KEY_MARKER = r"-----{edge} (?:[A-Z0-9]+ )*PRIVATE KEY(?: BLOCK)?-----"
# Whitespace, newlines escaped one or more times, and file-viewer line numbers.
_KEY_GAP = r"(?:\s|\\+[rnt]|\d+(?=\s|\\+t)|[|:→])*"
_PRIVATE_KEY = (
    _KEY_MARKER.format(edge="BEGIN")
    + _KEY_GAP
    + r"[A-Za-z0-9+/]{20}(?:[A-Za-z0-9+/=\s|:→]|\\+[rnt])*"
    + f"(?:{_KEY_MARKER.format(edge='END')})?"
)

# Credential-shaped substrings. Order matters: whole blocks go first.
_PATTERNS: tuple[tuple[re.Pattern[str], str], ...] = (
    (re.compile(_PRIVATE_KEY), "[REDACTED-PRIVATE-KEY]"),
    (re.compile(r"\bsk-[A-Za-z0-9][A-Za-z0-9-]{10,}\b"), "sk-[REDACTED]"),
    (re.compile(r"\bghp_[A-Za-z0-9]{20,}\b"), "ghp_[REDACTED]"),
    (re.compile(r"gh[osur]_[A-Za-z0-9]{20,}"), "gh_[REDACTED]"),
    (re.compile(r"github_pat_[A-Za-z0-9_]{20,}"), "github_pat_[REDACTED]"),
    (re.compile(r"glpat-[A-Za-z0-9_-]{20,}"), "glpat-[REDACTED]"),
    (re.compile(r"lin_(api|oauth)_[A-Za-z0-9]{20,}"), r"lin_\1_[REDACTED]"),
    (re.compile(r"xox[abprs]-[A-Za-z0-9-]{10,}"), "xox-[REDACTED]"),
    (re.compile(r"AIza[0-9A-Za-z_-]{35}"), "AIza[REDACTED]"),
    (re.compile(r"\b(AKIA|ASIA)[0-9A-Z]{16}\b"), r"\1[REDACTED]"),
    (re.compile(r"\bxai-[A-Za-z0-9]{8,}\b"), "xai-[REDACTED]"),
    (
        re.compile(r"eyJ[A-Za-z0-9_-]{10,}\.eyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}"),
        "[REDACTED-JWT]",
    ),
    (re.compile(r"\bBearer\s+[A-Za-z0-9._-]{8,}\b", re.IGNORECASE), "Bearer [REDACTED]"),
    # scheme://user:password@host
    (
        re.compile(r"([a-z][a-z0-9+.-]+://[^/\s:@'\"]*:)[^/\s:@'\"$\{\[<*]{3,}(?=@)"),
        r"\1[REDACTED]",
    ),
    # FOO_TOKEN=value, and the lower-case AWS names found in credential files
    (
        re.compile(
            r"((?:SECRET|TOKEN|PASSWORD|API_?KEY|aws_secret_access_key|aws_session_token)"
            r"[A-Z0-9_]*[ \t]*[=:][ \t]*['\"]?)[A-Za-z0-9_\-/+=.]{16,}"
        ),
        r"\1[REDACTED]",
    ),
    # connection strings: Password=value;
    (
        re.compile(r"\b((?:password|pwd)=)[^;\s'\"$\{\[<*]{6,}(?=;)", re.IGNORECASE),
        r"\1[REDACTED]",
    ),
)


def redact(text: str) -> str:
    """Return text with credential-shaped substrings removed."""
    out = text
    for pattern, replacement in _PATTERNS:
        out = pattern.sub(replacement, out)
    return out
