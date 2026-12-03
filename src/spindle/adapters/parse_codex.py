"""Codex rollout ingest. Read-only on agent store paths.

What a person typed is recorded as an ``item_completed`` ``UserMessage`` event
in current rollouts, as ``user_message`` in earlier ones, and only as a
``response_item`` user message otherwise. The most reliable source in a file is
used; a lesser one counts only for turns recorded before it that it does not
repeat, as when an older session is resumed by a newer Codex.
Subagent rollouts and sessions with no typed turn are skipped.
"""

from __future__ import annotations

import json
import re
from collections import Counter
from collections.abc import Iterable
from pathlib import Path
from typing import Any

from spindle.adapters.codex import CodexAdapter, iter_rollout_paths
from spindle.adapters.transcript import TurnLog, block_text, jsonl_rows, report_skips
from spindle.types import Session, TurnRole

_TAG_NAME = re.compile(r"<([A-Za-z_][\w-]*)")
_LONE_TAG = re.compile(r"<[^<>]*>")
_AGENTS_HEADER = "# AGENTS.md"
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
    except (ValueError, RecursionError):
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
    except (ValueError, RecursionError):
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


def _is_injected(block: str) -> bool:
    """Context Codex adds as a user block: a wrapped pair, a lone tag or AGENTS.md."""
    text = block.strip()
    if text.startswith(_AGENTS_HEADER):
        return True
    if _REPLY.match(text):
        return False
    if _LONE_TAG.fullmatch(text):
        return True
    name = _TAG_NAME.match(text)
    return name is not None and text.endswith(f"</{name.group(1)}>")


def _typed_blocks(content: object) -> str:
    if isinstance(content, str):
        return "" if _is_injected(content) else content
    blocks = content if isinstance(content, list) else []
    texts = (block_text([block], *_TEXT_BLOCKS) for block in blocks)
    return "\n".join(text for text in texts if text and not _is_injected(text))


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
    if payload.get("role") == "assistant":
        return None, "assistant", block_text(payload.get("content"), *_TEXT_BLOCKS), False
    if payload.get("role") == "user":
        return _RESPONSE, "human", _answers(_typed_blocks(payload.get("content"))), False
    return None


def _is_subagent(meta: dict[str, Any]) -> bool:
    source = meta.get("source")
    return isinstance(source, dict) and "subagent" in source


def _human_rows(records: list[_Record], candidates: Iterable[int]) -> set[int]:
    """Which of the candidate human records to keep.

    All of the most reliable source, plus lesser records that come before it and
    do not repeat one of its bodies. Those are sorted out the same way.
    """
    remaining = list(candidates)
    kept: set[int] = set()
    while remaining:
        best = min(source for index in remaining if (source := records[index][0]) is not None)
        chosen = [index for index in remaining if records[index][0] == best]
        kept.update(chosen)
        repeats = Counter(records[index][2].strip() for index in chosen)
        earlier: list[int] = []
        for index in remaining:
            if index >= chosen[0]:
                break
            body = records[index][2].strip()
            if repeats[body]:
                repeats[body] -= 1
            else:
                earlier.append(index)
        remaining = earlier
    return kept


def _parse_file(path: Path) -> Session | str:
    """The session in one rollout, or why it was left out."""
    meta: dict[str, Any] | None = None
    updated_at: str | None = None
    records: list[_Record] = []
    for row in jsonl_rows(path, "codex"):
        if not isinstance(row.get("payload"), dict):
            continue
        if isinstance(row.get("timestamp"), str):
            updated_at = row["timestamp"]
        if row.get("type") == "session_meta":
            # Later session_meta rows describe a parent thread, not this file.
            if meta is None:
                meta = row["payload"]
                if _is_subagent(meta):
                    return "subagent rollout(s)"
            continue
        record = _record(row.get("type"), row["payload"])
        if record is not None:
            records.append(record)
    typed = _human_rows(
        records,
        (
            i
            for i, (source, _, body, _) in enumerate(records)
            if source is not None and body.strip()
        ),
    )
    if not typed:
        return "rollout(s) with no typed turn"
    turns = TurnLog()
    for index, (source, role, body, failed) in enumerate(records):
        if role == "tool":
            turns.add_tool(body, failed=failed)
        elif source is None or index in typed:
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
    skipped: Counter[str] = Counter()
    for path in iter_rollout_paths(CodexAdapter(), home):
        session = _parse_file(path)
        if isinstance(session, str):
            skipped[session] += 1
            continue
        held = found.get(session.session_id)
        if held is None or len(session.turns) > len(held.turns):
            found[session.session_id] = session
    report_skips("codex", skipped)
    return list(found.values())
