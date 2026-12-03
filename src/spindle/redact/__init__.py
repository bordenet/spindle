"""Redaction before persist. Stdlib only; always on.

This covers common credential shapes. It is not a secret scanner, so the
spindle database should still be treated as sensitive.

Every repeated part is bounded or anchored: bodies can be megabytes of tool
output, and an unbounded prefix makes a pattern quadratic.
"""

from __future__ import annotations

import re

_KEY_MARKER = r"-----{edge} (?:[A-Z0-9]+ )*PRIVATE KEY(?: BLOCK)?-----"
_BEGIN = _KEY_MARKER.format(edge="BEGIN")
_END = _KEY_MARKER.format(edge="END")
# A whole block, whatever sits between the markers.
_PAIRED_KEY = _BEGIN + r"(?:(?!-----BEGIN)[\s\S]){0,16384}?" + _END
# A block cut off before its END marker. Between base64 runs allow whitespace,
# escaped newlines, file-viewer or grep line numbers and diff markers.
_KEY_GAP = r"(?:\s|\\+[rnt]|\d+(?=\s|\\+t|[|:→])|[|:→-])"
_KEY_HEADER = r"(?:(?:Proc-Type|DEK-Info|Version|Comment|Charset|Hash|MessageID):[^\n\\]{0,200})"
_KEY_RUN = r"(?:[A-Za-z0-9+/=]|\\+/){16,}"
_CUT_KEY = f"{_BEGIN}(?:{_KEY_GAP}|{_KEY_HEADER})*{_KEY_RUN}(?:{_KEY_GAP}+{_KEY_RUN})*"

# A value that is a variable, template or already-redacted marker is left alone.
_NOT_PLACEHOLDER = r"(?![$\{\[<*])"
# Closing quote of the name, the separator, opening quote of the value. Quotes
# may be backslash-escaped when JSON is nested in JSON.
_ASSIGN = r"\\{0,8}[\"']?[ \t]{0,8}[=:][ \t]{0,8}\\{0,8}[\"']?"

# Credential-shaped substrings. Order matters: whole blocks and known token
# shapes go before the generic assignments.
_PATTERNS: tuple[tuple[re.Pattern[str], str], ...] = (
    (re.compile(_PAIRED_KEY), "[REDACTED-PRIVATE-KEY]"),
    (re.compile(_CUT_KEY), "[REDACTED-PRIVATE-KEY]"),
    (re.compile(r"\bsk-[A-Za-z0-9][A-Za-z0-9_-]{10,}"), "sk-[REDACTED]"),
    (re.compile(r"\b([sr]k_(?:live|test))_[A-Za-z0-9]{16,}"), r"\1_[REDACTED]"),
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
        # the signature may be missing or cut off
        re.compile(r"eyJ[A-Za-z0-9_-]{10,4096}\.eyJ[A-Za-z0-9_-]{10,}(?:\.[A-Za-z0-9_-]*)?"),
        "[REDACTED-JWT]",
    ),
    (re.compile(r"\bBearer\s+[A-Za-z0-9._~+/=-]{8,}", re.IGNORECASE), "Bearer [REDACTED]"),
    (
        re.compile(
            r"\b(Authorization\\{0,8}[\"']?:\s{0,8}\\{0,8}[\"']?Basic\s+)[A-Za-z0-9+/=]{8,}",
            re.IGNORECASE,
        ),
        r"\1[REDACTED]",
    ),
    # scheme://user:password@host, up to the last @ before the path
    (
        re.compile(
            r"(\b[a-z][a-z0-9+.-]{1,30}://[^/\s:@'\"]{0,256}:)"
            + _NOT_PLACEHOLDER
            + r"[^/\s'\"]{3,512}(?=@)"
        ),
        r"\1[REDACTED]",
    ),
    # FOO_TOKEN=value, "API_KEY": "value", and the AWS credential names
    (
        re.compile(
            r"((?:SECRET|TOKEN|PASSWORD|API_?KEY|SecretAccessKey|SessionToken"
            r"|aws_secret_access_key|aws_session_token)[A-Z0-9_]{0,64}"
            + _ASSIGN
            + ")"
            + _NOT_PLACEHOLDER
            + r"[^\s\"'\\]{12,}"
        ),
        r"\1[REDACTED]",
    ),
    # lower-case names: only a value holding a digit, so code is mostly spared
    (
        re.compile(
            r"((?<![A-Za-z])(?:password|passwd|api[_-]?key|client[_-]?secret"
            r"|(?:access|auth|refresh|session)[_-]?token)"
            + _ASSIGN
            + ")"
            + _NOT_PLACEHOLDER
            + r"(?=[^\s\"'\\;,)]{0,128}\d)[^\s\"'\\;,)]{8,}",
            re.IGNORECASE,
        ),
        r"\1[REDACTED]",
    ),
    # bare token or secret: only a long value mixing letters and digits
    (
        re.compile(
            r"((?<![A-Za-z])(?:client[_-]?)?(?:token|secret)"
            + _ASSIGN
            + ")"
            + r"(?=[A-Za-z_+=-]{0,128}\d)(?=[0-9_+=-]{0,128}[A-Za-z])[A-Za-z0-9_+=-]{20,}",
            re.IGNORECASE,
        ),
        r"\1[REDACTED]",
    ),
    # connection strings: Password=value
    (
        re.compile(
            r"\b((?:password|pwd)=)" + _NOT_PLACEHOLDER + r"[^;\s\"']{6,512}(?=;|[\"'\s]|$)",
            re.IGNORECASE,
        ),
        r"\1[REDACTED]",
    ),
)


def redact(text: str) -> str:
    """Return text with credential-shaped substrings removed."""
    out = text
    for pattern, replacement in _PATTERNS:
        out = pattern.sub(replacement, out)
    return out
