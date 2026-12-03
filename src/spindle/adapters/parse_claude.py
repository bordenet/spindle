"""Claude Code transcript ingest. Read-only on agent store paths.

Claude Code writes many things as ``user`` rows: tool results, hook and system
reminders, task notifications, messages from other agents, compaction summaries
and scripted (SDK) prompts. Only text a person typed becomes a ``human`` turn.
Subagent transcripts and sessions with no typed turn are skipped.
"""

from __future__ import annotations

import re
from collections import Counter
from pathlib import Path
from typing import Any

from spindle.adapters.claude_code import ClaudeCodeAdapter
from spindle.adapters.transcript import TurnLog, block_text, jsonl_rows, report_skips
from spindle.types import Session

_SUBAGENT_DIR = "subagents"
_HIDDEN_FLAGS = ("isMeta", "isCompactSummary", "isVisibleInTranscriptOnly")
_SCRIPTED_SOURCES = ("sdk", "system")
_INJECTED_OPEN = re.compile(r"<(system-reminder|pasted_content)\b[^<>]*>")
_NOT_TYPED = ("<local-command", "<bash-", "<task-notification", "[Request interrupted by user")
_COMMAND = ("<command-name>", "<command-message>")
_COMMAND_ARGS = re.compile(r"<command-args>(.*?)</command-args>", re.S)


def _is_typed(row: dict[str, Any]) -> bool:
    if any(row.get(flag) for flag in _HIDDEN_FLAGS):
        return False
    origin = row.get("origin")
    if isinstance(origin, dict) and origin.get("kind"):
        return bool(origin["kind"] == "human")
    return row.get("promptSource") not in _SCRIPTED_SOURCES


def _strip_injected(text: str) -> str:
    """Remove injected blocks. One pass, however many tags are left unclosed."""
    kept: list[str] = []
    pos = 0
    unclosed: set[str] = set()
    for opening in _INJECTED_OPEN.finditer(text):
        name = opening.group(1)
        if opening.start() < pos or name in unclosed:
            continue
        closing = re.compile(rf"</{name}\b[^<>]*>").search(text, opening.end())
        if closing is None:
            unclosed.add(name)
            continue
        kept.append(text[pos : opening.start()])
        pos = closing.end()
    kept.append(text[pos:])
    return "".join(kept)


def _typed_text(text: str) -> str:
    """Remove injected and pasted blocks; keep a slash command's typed arguments."""
    cleaned = _strip_injected(text).strip()
    if cleaned.startswith(_COMMAND):
        match = _COMMAND_ARGS.search(cleaned)
        return match.group(1).strip() if match else ""
    if cleaned.startswith(_NOT_TYPED):
        return ""
    return cleaned


def _add_user(turns: TurnLog, row: dict[str, Any], content: object) -> None:
    if isinstance(content, list):
        for block in content:
            if isinstance(block, dict) and block.get("type") == "tool_result":
                flag = block.get("is_error")
                turns.add_tool(
                    block_text(block.get("content")),
                    failed=flag if isinstance(flag, bool) else None,
                )
    if _is_typed(row):
        turns.add("human", _typed_text(block_text(content)))


def _parse_file(path: Path) -> Session | None:
    turns = TurnLog()
    cwd: str | None = None
    updated_at: str | None = None
    for row in jsonl_rows(path, "claude-code"):
        if row.get("isSidechain"):
            continue
        if cwd is None and isinstance(row.get("cwd"), str):
            cwd = row["cwd"]
        kind = row.get("type")
        message = row.get("message")
        content = message.get("content") if isinstance(message, dict) else None
        if kind == "user":
            _add_user(turns, row, content)
        elif kind == "assistant":
            turns.add("assistant", block_text(content))
        elif kind in ("tool_result", "tool-output"):
            nested = row.get("tool_result")
            result = nested if isinstance(nested, dict) else {}
            body = block_text(row.get("content") or result.get("content"))
            flags = (row.get("is_error"), result.get("is_error"))
            failed = (
                any(flag is True for flag in flags)
                if any(isinstance(flag, bool) for flag in flags)
                else None
            )
            turns.add_tool(body, failed=failed)
        else:
            continue
        if isinstance(row.get("timestamp"), str):
            updated_at = row["timestamp"]
    if not turns.has_human():
        return None
    return Session(
        agent="claude-code",
        session_id=path.stem,
        cwd=cwd,
        source_path=str(path),
        updated_at=updated_at,
        turns=tuple(turns.items),
    )


def parse_claude_code(home: Path) -> list[Session]:
    sessions: list[Session] = []
    skipped: Counter[str] = Counter()
    for root in ClaudeCodeAdapter().store_roots(home):
        if not root.is_dir():
            continue
        for path in sorted(root.rglob("*.jsonl")):
            if not path.is_file():
                continue
            if _SUBAGENT_DIR in path.relative_to(root).parts:
                skipped["subagent transcript(s)"] += 1
                continue
            session = _parse_file(path)
            if session is None:
                skipped["transcript(s) with no typed turn"] += 1
            else:
                sessions.append(session)
    report_skips("claude-code", skipped)
    return sessions
