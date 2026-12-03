"""Deterministic signals from user feedback and recorded tool outcomes."""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Literal

FindingCategory = Literal["explicit", "behavioral", "outcome", "corrective"]

_HARD = "[hard-profanity]"
_MID = "[mid-profanity]"
_WEAK = "[weak-profanity]"

_CORRECTION = re.compile(
    r"(?i)^(?:"
    r"no[.,!]\s+(?!(?:thanks|thank you|go ahead)\b)\w|"
    r"no (?:change|improvement|progress|changes landed)\b|"
    r"not (?:that\b|what i (?:asked|wanted)\b)|wrong\b|"
    r"(?:much|even) worse\b|still (?:broken|wrong|failing|not working)\b|"
    r"(?:that|this|it) (?:is|was|looks) (?:still |completely )?wrong\b|"
    r"(?:(?:why (?:did|are|do) )?you (?:have |just )?"
    r"(?:overwrote|ignored|missed|forgot|broke|misunderstood|used the wrong|rolled back to))\b|"
    r"why are you (?:committing|pushing)\b.{0,90}\bunverified\b|"
    r"i (?:already )?(?:asked|told) you to\b|i did not authorize\b|"
    r"(?:please )?(?:undo|roll back|revert)\b|stop \w+ing\b)"
)
_OUTCOME_ABANDON = re.compile(r"(?i)^forget it\b|\bi(?: will|'ll) do this (?:myself|my \w+ self)\b")
_WORD = re.compile(r"[A-Za-z]{3,}")
_CLAUSE = re.compile(r"\n+|(?<=[.!?;])\s+")
_PAYLOAD = re.compile(r"`{3,}|~{3,}|<pasted_content\b[^>]*>", re.I)
_PASTED_END = re.compile(r"</pasted_content\b[^>]*>", re.I)
_MARKDOWN_SECTION = re.compile(r"\n[ \t]*(?:#{1,6}[ \t]+\S|:::[a-z])", re.I)
_NEW_TASK = re.compile(r"(?i)^\s*(?:new (?:task|topic)|next (?:task|candidate)|switching topics)\b")
_COURTESY = re.compile(
    r"(?i)^(?:(?:please|just|now|also)\s+|(?:as i said|to be clear|again)[:,]\s*|"
    r"(?:i want you to|you need to)\s+)+"
)
_ACTION = re.compile(
    r"^(?:(?:do not|never|only)\s+\S|"
    r"(?:add|archive|change|check|create|edit|fix|keep|leave|make|move|open|"
    r"preserve|publish|read|remove|replace|restore|revert|run|save|send|"
    r"set|show|stop|switch|update|use|verify|write)\s+\S)"
)
_GENERIC = {"keep going", "try again", "stop now"}
_UNNAMED_TARGET = re.compile(r"^[a-z]+ (?:it|this|that|them)\b(?: now| again)?$")
_MAX_INSTRUCTION_CHARS = 800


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


def user_prose(body: str) -> str:
    """Keep the user's prose around delimited excerpts and Markdown block quotes."""
    text = "\n".join(line for line in body.splitlines() if not line.lstrip().startswith(">"))
    parts: list[str] = []
    start = 0
    while (opening := _PAYLOAD.search(text, start)) is not None:
        parts.append(text[start : opening.start()])
        marker = opening[0]
        if marker.startswith("<"):
            closing = _PASTED_END.search(text, opening.end())
            if closing is None:
                return "\n".join(parts)
            start = closing.end()
        else:
            line_start = text.rfind("\n", 0, opening.start()) + 1
            if not text[line_start : opening.start()].strip():
                closing_fence = re.compile(
                    rf"(?m)^[ \t]{{0,3}}{re.escape(marker[0])}{{{len(marker)},}}[ \t]*$"
                )
                closing = closing_fence.search(text, opening.end())
                if closing is None:
                    return "\n".join(parts)
                start = closing.end()
            else:
                end = text.find(marker, opening.end())
                if end < 0:
                    return "\n".join(parts)
                start = end + len(marker)
    parts.append(text[start:])
    return "\n".join(parts)


def starts_new_task(prose: str) -> bool:
    return _NEW_TASK.match(prose) is not None


def instruction_keys(prose: str) -> set[str]:
    """Extract comparable imperative clauses, preserving targets and negation."""
    keys: set[str] = set()
    prefix = prose.strip()[: _MAX_INSTRUCTION_CHARS + 1]
    opening = _MARKDOWN_SECTION.split(prefix, maxsplit=1)[0]
    clauses = _CLAUSE.split(opening)
    if len(opening) > _MAX_INSTRUCTION_CHARS:
        clauses.pop()  # The last clause may be cut off mid-instruction.
    for clause in clauses:
        clause = clause.strip().lstrip("-*• ").replace("’", "'").casefold()
        clause = _COURTESY.sub("", clause)
        if clause.startswith("don't "):
            clause = "do not " + clause[len("don't ") :]
        key = " ".join(clause.rstrip(".!?; ").replace("`", "").split())
        if _ACTION.match(key) and key not in _GENERIC and not _UNNAMED_TARGET.match(key):
            keys.add(key)
    return keys


def _is_all_caps_instruction(text: str) -> bool:
    letters = [c for c in text if c.isalpha()]
    if len(letters) < 8:
        return False
    upper = sum(1 for c in letters if c.isupper())
    if upper / len(letters) < 0.85:
        return False
    return _WORD.search(text) is not None


def detect_human_explicit(
    body: str, *, attempted: bool, repeated: str | None, has_instruction: bool
) -> list[RawFinding]:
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
    correction = attempted and (
        _CORRECTION.match(body.strip()) is not None
        or any(_CORRECTION.match(part.strip()) for part in _CLAUSE.split(body))
    )
    if correction:
        findings.append(RawFinding("explicit.correction", "correction", "explicit", 2, excerpt))
    if (has_instruction or correction) and _is_all_caps_instruction(body):
        findings.append(RawFinding("explicit.all_caps", "all_caps", "explicit", 1, excerpt))
    if repeated is not None:
        findings.append(
            RawFinding(
                "explicit.repeated",
                "repeated_instruction",
                "explicit",
                1,
                _excerpt(repeated),
            )
        )
    abandoned = bool(_OUTCOME_ABANDON.search(body.strip().replace("’", "'")))
    if abandoned:
        findings.append(RawFinding("outcome.not_achieved", "abandoned", "outcome", 0, excerpt))
    if attempted and (correction or repeated is not None or abandoned):
        findings.append(RawFinding("corrective.turn", "corrective_turn", "corrective", 0, excerpt))
    return findings


def detect_tool_behavioral(body: str, *, status: str | None) -> list[RawFinding]:
    excerpt = _excerpt(body) or "Tool reported failure without output."
    if status == "failure":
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
