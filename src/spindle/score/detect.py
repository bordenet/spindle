"""Deterministic frustration-signal detection on ingested turn text."""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Literal

FindingCategory = Literal["explicit", "behavioral", "outcome", "corrective"]

_HARD = "[hard-profanity]"
_MID = "[mid-profanity]"
_WEAK = "[weak-profanity]"

_CORRECTION = re.compile(
    r"(?i)^(?:no\.?\s|not that|wrong\b|stop\b.{0,40}\b(?:wrong|that))",
)
_OUTCOME_ABANDON = re.compile(r"(?i)\bforget it\b|\bi will do this myself\b")
_TOOL_ERROR = re.compile(
    r"(?i)(?:command not found|exit code|error:|\bzsh:\d+:|errno |traceback \(most recent)",
)
_WORD = re.compile(r"[A-Za-z]{3,}")


@dataclass(frozen=True, slots=True)
class RawFinding:
    signal_class: str
    signal_kind: str
    category: FindingCategory
    weight: int
    excerpt: str


def _excerpt(text: str, limit: int = 120) -> str:
    cleaned = " ".join(text.split())
    if len(cleaned) <= limit:
        return cleaned
    return cleaned[: limit - 1] + "…"


def _has_repeated_instruction(text: str) -> bool:
    parts = [p.strip() for p in re.split(r"[.!?]\s+", text) if p.strip()]
    if len(parts) < 2:
        return False
    normalized = [p.casefold() for p in parts]
    return len(normalized) != len(set(normalized))


def _is_all_caps_instruction(text: str) -> bool:
    letters = [c for c in text if c.isalpha()]
    if len(letters) < 8:
        return False
    upper = sum(1 for c in letters if c.isupper())
    if upper / len(letters) < 0.85:
        return False
    return _WORD.search(text) is not None


def detect_human_explicit(body: str) -> list[RawFinding]:
    findings: list[RawFinding] = []
    excerpt = _excerpt(body)
    if _HARD in body:
        findings.append(
            RawFinding(
                "explicit.profanity",
                "profanity_hard",
                "explicit",
                6,
                excerpt,
            )
        )
    if _MID in body:
        findings.append(
            RawFinding(
                "explicit.profanity",
                "profanity_mid",
                "explicit",
                3,
                excerpt,
            )
        )
    if _WEAK in body:
        findings.append(
            RawFinding(
                "explicit.profanity",
                "profanity_weak",
                "explicit",
                0,
                excerpt,
            )
        )
    if _CORRECTION.search(body.strip()):
        findings.append(RawFinding("explicit.correction", "correction", "explicit", 2, excerpt))
    if _is_all_caps_instruction(body):
        findings.append(RawFinding("explicit.all_caps", "all_caps", "explicit", 1, excerpt))
    if _has_repeated_instruction(body):
        findings.append(
            RawFinding(
                "explicit.repeated",
                "repeated_instruction",
                "explicit",
                1,
                excerpt,
            )
        )
    if _OUTCOME_ABANDON.search(body):
        findings.append(RawFinding("outcome.not_achieved", "abandoned", "outcome", 0, excerpt))
    return findings


def detect_tool_behavioral(body: str) -> list[RawFinding]:
    excerpt = _excerpt(body)
    if _TOOL_ERROR.search(body):
        return [
            RawFinding(
                "behavioral.tool_error",
                "tool_error",
                "behavioral",
                0,
                excerpt,
            )
        ]
    return []


def is_corrective_human_turn(body: str, prior_was_agent_attempt: bool) -> RawFinding | None:
    """First-cut corrective turn: human redirect after assistant/tool work."""
    if not prior_was_agent_attempt:
        return None
    explicit = detect_human_explicit(body)
    corrective_kinds = {
        "correction",
        "profanity_hard",
        "profanity_mid",
        "all_caps",
        "repeated_instruction",
    }
    if any(f.signal_kind in corrective_kinds for f in explicit):
        return RawFinding(
            "corrective.turn",
            "corrective_turn",
            "corrective",
            0,
            _excerpt(body),
        )
    if _OUTCOME_ABANDON.search(body):
        return RawFinding(
            "corrective.turn",
            "corrective_turn",
            "corrective",
            0,
            _excerpt(body),
        )
    return None
