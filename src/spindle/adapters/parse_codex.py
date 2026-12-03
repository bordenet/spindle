"""Codex rollout ingest. Read-only on agent store paths.

What a person typed is recorded as an ``item_completed`` ``UserMessage`` event
in current rollouts, as ``user_message`` in earlier ones, and only as a
``response_item`` user message otherwise; one of the three is used per file.
Subagent rollouts and sessions with no typed turn are skipped.
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from spindle.adapters.codex import CodexAdapter, iter_rollout_paths
from spindle.adapters.transcript import TurnLog, block_text
from spindle.types import Session, TurnRole

_INJECTED = re.compile(r"^\s*(?:<[a-z_]+|# AGENTS\.md)")
_REPLY = re.compile(r"^\s*<send_user_message_question_reply>(.*)</\w+>\s*$", re.S)
_OUTPUTS = ("function_call_output", "custom_tool_call_output")
_TEXT_BLOCKS = ("input_text", "output_text", "text")
# Human-text sources, most reliable first.
_ITEM, _EVENT, _RESPONSE = 0, 1, 2

# (human source or None, role, body, failed)
_Record = tuple[int | None, TurnRole, str, bool]


def _answers(text: str) -> str:
    """Unwrap a reply to an agent's question down to what the person answered."""
    match = _REPLY.match(text)
    if match is None:
        return text
    try:
        payload = json.loads(match.group(1))
    except json.JSONDecodeError:
        return ""
    items = payload if isinstance(payload, list) else [payload]
    found = (item.get("answer") for item in items if isinstance(item, dict))
    return "\n".join(answer for answer in found if isinstance(answer, str))


def _failed(chunk: str) -> bool:
    if chunk.startswith("Script failed"):
        return True
    if not chunk.startswith("{"):
        return False
    try:
        payload = json.loads(chunk)
    except json.JSONDecodeError:
        return False
    if not isinstance(payload, dict):
        return False
    code = payload.get("exit_code")
    return (isinstance(code, int) and code != 0) or payload.get("isError") is True


def _tool_record(output: object) -> _Record:
    if isinstance(output, str):
        chunks = [output]
    elif isinstance(output, list):
        chunks = [block_text([block], *_TEXT_BLOCKS) for block in output]
    else:
        chunks = []
    body = "\n".join(chunk for chunk in chunks if chunk)
    return None, "tool", body, any(_failed(chunk) for chunk in chunks)


def _record(kind: object, payload: dict[str, Any]) -> _Record | None:
    inner = payload.get("type")
    if kind == "event_msg":
        if inner == "user_message" and isinstance(payload.get("message"), str):
            return _EVENT, "human", _answers(payload["message"]), False
        item = payload.get("item")
        if (
            inner == "item_completed"
            and isinstance(item, dict)
            and item.get("type") == "UserMessage"
        ):
            text = block_text(item.get("content"), *_TEXT_BLOCKS)
            return _ITEM, "human", _answers(text), False
        return None
    if kind != "response_item":
        return None
    if inner in _OUTPUTS:
        return _tool_record(payload.get("output") or payload.get("content"))
    if inner != "message":
        return None
    text = block_text(payload.get("content"), *_TEXT_BLOCKS)
    if payload.get("role") == "assistant":
        return None, "assistant", text, False
    if payload.get("role") == "user":
        if _INJECTED.match(text) and not _REPLY.match(text):
            return None
        return _RESPONSE, "human", _answers(text), False
    return None


def _is_subagent(meta: dict[str, Any]) -> bool:
    source = meta.get("source")
    return isinstance(source, dict) and "subagent" in source


def _parse_file(path: Path) -> Session | None:
    try:
        lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError:
        return None
    meta: dict[str, Any] | None = None
    updated_at: str | None = None
    records: list[_Record] = []
    for line in lines:
        try:
            row = json.loads(line)
        except json.JSONDecodeError:
            continue
        if not isinstance(row, dict) or not isinstance(row.get("payload"), dict):
            continue
        if isinstance(row.get("timestamp"), str):
            updated_at = row["timestamp"]
        if row.get("type") == "session_meta":
            # Later session_meta rows describe a parent thread, not this file.
            if meta is None:
                meta = row["payload"]
                if _is_subagent(meta):
                    return None
            continue
        record = _record(row.get("type"), row["payload"])
        if record is not None:
            records.append(record)
    sources = [source for source, _, body, _ in records if source is not None and body.strip()]
    if not sources:
        return None
    best = min(sources)
    turns = TurnLog()
    for source, role, body, failed in records:
        if role == "tool":
            turns.add_tool(body, failed=failed)
        elif source is None or source == best:
            turns.add(role, body)
    meta = meta or {}
    ident = meta.get("id") or meta.get("thread_id")
    cwd = meta.get("cwd")
    return Session(
        agent="codex",
        session_id=str(ident) if ident else path.stem.removeprefix("rollout-"),
        cwd=cwd if isinstance(cwd, str) else None,
        source_path=str(path),
        updated_at=updated_at,
        turns=tuple(turns.items),
    )


def parse_codex(home: Path) -> list[Session]:
    """One session per id; between copies of one id, the one with more turns wins."""
    found: dict[str, Session] = {}
    for path in iter_rollout_paths(CodexAdapter(), home):
        session = _parse_file(path)
        if session is None:
            continue
        held = found.get(session.session_id)
        if held is None or len(session.turns) > len(held.turns):
            found[session.session_id] = session
    return list(found.values())
