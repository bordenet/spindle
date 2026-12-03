"""Claude Code transcript ingest. Read-only on agent store paths.

Claude Code writes many things as ``user`` rows: tool results, hook and system
reminders, task notifications, messages from other agents, compaction summaries
and scripted (SDK) prompts. Only text a person typed becomes a ``human`` turn.
Subagent transcripts and sessions with no typed turn are skipped.
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from spindle.adapters.claude_code import ClaudeCodeAdapter
from spindle.adapters.transcript import TurnLog, block_text
from spindle.types import Session

_SUBAGENT_DIR = "subagents"
_HIDDEN_FLAGS = ("isMeta", "isCompactSummary", "isVisibleInTranscriptOnly")
_SCRIPTED_SOURCES = ("sdk", "system")
_INJECTED_BLOCKS = re.compile(r"<(system-reminder|pasted_content)\b[^>]*>.*?</\1\b[^>]*>", re.S)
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


def _typed_text(text: str) -> str:
    """Remove injected and pasted blocks; keep a slash command's typed arguments."""
    cleaned = _INJECTED_BLOCKS.sub("", text).strip()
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
                turns.add_tool(
                    block_text(block.get("content")), failed=block.get("is_error") is True
                )
    if _is_typed(row):
        turns.add("human", _typed_text(block_text(content)))


def _parse_file(path: Path) -> Session | None:
    try:
        lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError:
        return None
    turns = TurnLog()
    cwd: str | None = None
    updated_at: str | None = None
    for line in lines:
        try:
            row = json.loads(line)
        except json.JSONDecodeError:
            continue
        if not isinstance(row, dict) or row.get("isSidechain"):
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
            raw = row.get("content") or (
                nested.get("content") if isinstance(nested, dict) else None
            )
            turns.add_tool(block_text(raw), failed=row.get("is_error") is True)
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
    for root in ClaudeCodeAdapter().store_roots(home):
        if not root.is_dir():
            continue
        for path in sorted(root.rglob("*.jsonl")):
            if not path.is_file() or _SUBAGENT_DIR in path.relative_to(root).parts:
                continue
            session = _parse_file(path)
            if session is not None:
                sessions.append(session)
    return sessions
