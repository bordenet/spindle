"""Auggie CLI ingest: sessions-v2 JSONL and legacy sessions JSON.

Only text the human typed becomes a ``human`` turn. Hook context, background
notifications, compaction summaries, IDE state, thinking and expanded skill
bodies are left out.
"""

from __future__ import annotations

import json
from pathlib import Path

from spindle.adapters.augment import AugmentAdapter
from spindle.adapters.transcript import TurnLog, block_text
from spindle.types import Session

_SKILL_OPEN = "<skill name="
_SKILL_CLOSE = "</skill>"


def _typed_text(text: str) -> str:
    """Drop an expanded skill body, keeping anything the human typed after it."""
    if not text.lstrip().startswith(_SKILL_OPEN):
        return text
    end = text.rfind(_SKILL_CLOSE)
    if end < 0:
        return ""
    return text[end + len(_SKILL_CLOSE) :].strip()


def _add_message(turns: TurnLog, message: dict[str, object]) -> None:
    role = message.get("role")
    if role == "user":
        turns.add("human", _typed_text(block_text(message.get("content"))))
    elif role == "assistant":
        turns.add("assistant", block_text(message.get("content")))
    elif role == "toolResult":
        turns.add_tool(block_text(message.get("content")), failed=message.get("isError") is True)
    elif role == "bashExecution":
        output = message.get("output")
        code = message.get("exitCode")
        failed = isinstance(code, int) and code != 0
        turns.add_tool(output if isinstance(output, str) else "", failed=failed)


def _parse_v2(path: Path) -> Session | None:
    try:
        lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError:
        return None
    session_id: str | None = None
    cwd: str | None = None
    updated_at: str | None = None
    turns = TurnLog()
    for line in lines:
        try:
            row = json.loads(line)
        except json.JSONDecodeError:
            continue  # a live session can end in a half-written line
        if not isinstance(row, dict):
            continue
        kind = row.get("type")
        stamp = row.get("timestamp")
        if kind == "session":
            ident = row.get("id")
            if isinstance(ident, str) and ident:
                session_id = ident
            where = row.get("cwd")
            if isinstance(where, str):
                cwd = where
            if isinstance(stamp, str):
                updated_at = stamp
        elif kind == "message":
            message = row.get("message")
            if isinstance(message, dict):
                _add_message(turns, message)
            if isinstance(stamp, str):
                updated_at = stamp
    if session_id is None or not turns.has_human():
        return None
    return Session(
        agent="augment",
        session_id=session_id,
        cwd=cwd,
        source_path=str(path),
        updated_at=updated_at,
        turns=tuple(turns.items),
    )


def _legacy_cwd(node: dict[str, object]) -> str | None:
    state = node.get("ide_state_node")
    if not isinstance(state, dict):
        return None
    folders = state.get("workspace_folders")
    if isinstance(folders, list) and folders and isinstance(folders[0], dict):
        root = folders[0].get("folder_root")
        if isinstance(root, str) and root:
            return root
    return None


def _parse_legacy(path: Path) -> Session | None:
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError):
        return None
    if not isinstance(payload, dict):
        return None
    session_id = payload.get("sessionId")
    history = payload.get("chatHistory")
    if not isinstance(session_id, str) or not session_id or not isinstance(history, list):
        return None
    cwd: str | None = None
    turns = TurnLog()
    for item in history:
        if not isinstance(item, dict) or item.get("isHistorySummary") is True:
            continue
        exchange = item.get("exchange")
        if not isinstance(exchange, dict):
            continue
        nodes = exchange.get("request_nodes")
        # Tool results answer the previous exchange, so they precede new human text.
        for node in nodes if isinstance(nodes, list) else []:
            if not isinstance(node, dict):
                continue
            cwd = cwd or _legacy_cwd(node)
            result = node.get("tool_result_node")
            if isinstance(result, dict):
                content = result.get("content")
                turns.add_tool(
                    content if isinstance(content, str) else "",
                    failed=result.get("is_error") is True,
                )
        request = exchange.get("request_message")
        if isinstance(request, str):
            turns.add("human", _typed_text(request))
        response = exchange.get("response_text")
        if isinstance(response, str):
            turns.add("assistant", response)
    if not turns.has_human():
        return None
    updated = payload.get("modified") or payload.get("created")
    return Session(
        agent="augment",
        session_id=session_id,
        cwd=cwd,
        source_path=str(path),
        updated_at=updated if isinstance(updated, str) else None,
        turns=tuple(turns.items),
    )


def _freshness(session: Session) -> tuple[str, int]:
    return (session.updated_at or "", len(session.turns))


def parse_augment_cli(home: Path) -> list[Session]:
    """Both CLI stores, one session per id.

    A sessions-v2 copy replaces a legacy one. Auggie can also hold the same id
    under two sessions-v2 directories; the most recently updated copy wins,
    then the one with more turns.
    """
    adapter = AugmentAdapter()
    found: dict[str, Session] = {}
    legacy = adapter.legacy_root(home)
    if legacy.is_dir():
        for path in sorted(legacy.glob("*.json")):
            session = _parse_legacy(path)
            if session is not None:
                found[session.session_id] = session
    current = adapter.sessions_v2_root(home)
    if current.is_dir():
        newest: dict[str, Session] = {}
        for path in sorted(current.glob("*/*.jsonl")):
            session = _parse_v2(path)
            if session is None:
                continue
            held = newest.get(session.session_id)
            if held is None or _freshness(session) > _freshness(held):
                newest[session.session_id] = session
        found.update(newest)
    return list(found.values())
