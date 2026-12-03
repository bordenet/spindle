"""Auggie CLI ingest: sessions-v2 JSONL and legacy sessions JSON.

Only text the human typed becomes a ``human`` turn. Hook context, background
notifications, compaction summaries, IDE state, thinking and expanded skill
bodies are left out.
"""

from __future__ import annotations

import json
from collections import Counter
from pathlib import Path

from spindle.adapters.augment import AugmentAdapter
from spindle.adapters.augment_tools import augment_result, tool_names
from spindle.adapters.transcript import (
    TurnLog,
    block_text,
    jsonl_rows,
    report_skips,
    strip_skill,
    tool_result_nodes,
    warn,
)
from spindle.types import Session, ToolResult

_AGENT = "augment"
_UNTYPED = "CLI session(s) with no typed turn"


def _add_message(turns: TurnLog, message: dict[str, object]) -> None:
    role = message.get("role")
    if role == "user":
        turns.add("human", strip_skill(block_text(message.get("content"))))
    elif role == "assistant":
        turns.add("assistant", block_text(message.get("content")))
    elif role == "toolResult":
        body = block_text(message.get("content"))
        is_error = message.get("isError")
        result = augment_result(
            body, name=message.get("toolName"), is_error=is_error, details=message.get("details")
        )
        turns.add_tool(body, failed=is_error is True, result=result)
    elif role == "bashExecution":
        output = message.get("output")
        code = message.get("exitCode")
        failed = isinstance(code, int) and code != 0
        result = ToolResult.from_fields(exit_code=code, name="bashExecution")
        if message.get("cancelled") is True:
            result = ToolResult("cancelled", result.name, result.exit_code)
        turns.add_tool(output if isinstance(output, str) else "", failed=failed, result=result)


def _parse_v2(path: Path) -> Session | None:
    session_id: str | None = None
    cwd: str | None = None
    updated_at: str | None = None
    turns = TurnLog()
    for row in jsonl_rows(path, _AGENT):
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
        agent=_AGENT,
        session_id=session_id,
        cwd=cwd,
        source_path=str(path),
        updated_at=updated_at,
        turns=tuple(turns.items),
    )


def _legacy_cwd(nodes: object) -> str | None:
    for node in nodes if isinstance(nodes, list) else []:
        state = node.get("ide_state_node") if isinstance(node, dict) else None
        folders = state.get("workspace_folders") if isinstance(state, dict) else None
        if isinstance(folders, list) and folders and isinstance(folders[0], dict):
            root = folders[0].get("folder_root")
            if isinstance(root, str) and root:
                return root
    return None


def _parse_legacy(path: Path) -> Session | None:
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError, RecursionError) as error:
        warn(_AGENT, f"cannot read {path}: {type(error).__name__}")
        return None
    if not isinstance(payload, dict):
        return None
    session_id = payload.get("sessionId")
    history = payload.get("chatHistory")
    if not isinstance(session_id, str) or not session_id or not isinstance(history, list):
        return None
    cwd: str | None = None
    exchanges = [
        exchange
        for item in history
        if isinstance(item, dict)
        and item.get("isHistorySummary") is not True
        and isinstance(exchange := item.get("exchange"), dict)
    ]
    names = tool_names(exchanges)
    turns = TurnLog()
    for exchange in exchanges:
        nodes = exchange.get("request_nodes")
        cwd = cwd or _legacy_cwd(nodes)
        turns.add_exchange(
            tool_result_nodes(nodes),
            exchange.get("request_message"),
            exchange.get("response_text"),
            names,
        )
    if not turns.has_human():
        return None
    updated = payload.get("modified") or payload.get("created")
    return Session(
        agent=_AGENT,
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
    skipped: Counter[str] = Counter()
    legacy = adapter.legacy_root(home)
    if legacy.is_dir():
        for path in sorted(legacy.glob("*.json")):
            session = _parse_legacy(path)
            if session is None:
                skipped[_UNTYPED] += 1
            else:
                found[session.session_id] = session
    current = adapter.sessions_v2_root(home)
    if current.is_dir():
        newest: dict[str, Session] = {}
        for path in sorted(current.glob("*/*.jsonl")):
            session = _parse_v2(path)
            if session is None:
                skipped[_UNTYPED] += 1
                continue
            held = newest.get(session.session_id)
            if held is None or _freshness(session) > _freshness(held):
                newest[session.session_id] = session
        found.update(newest)
    report_skips(_AGENT, skipped)
    return list(found.values())
