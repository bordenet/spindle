"""Augment VS Code extension conversations from each workspace's LevelDB.

Records are ``exchange:<conversation>:<uuid>`` JSON values. The extension keeps
an unanswered ``sent`` placeholder next to the finished exchange with the same
timestamp; only the fuller of the two is used. Checkpoint delimiters and
generated summaries are not turns.
"""

from __future__ import annotations

import json
import re
import sys
from collections.abc import Iterable
from pathlib import Path
from typing import Any

from spindle.adapters.augment import AugmentAdapter
from spindle.adapters.leveldb import read_store
from spindle.adapters.transcript import TurnLog
from spindle.types import Session

_STORE = ("Augment.vscode-augment", "augment-kv-store")
_PERCENT = re.compile(rb"%([0-9A-Fa-f]{2})")

Exchange = dict[str, Any]


def _folder_path(workspace: Path) -> str | None:
    try:
        payload = json.loads((workspace / "workspace.json").read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError):
        return None
    uri = payload.get("folder") if isinstance(payload, dict) else None
    if not isinstance(uri, str) or not uri.startswith("file://"):
        return None
    raw = uri[len("file://") :].encode("utf-8")
    decoded = _PERCENT.sub(lambda match: bytes([int(match.group(1), 16)]), raw)
    return decoded.decode("utf-8", "replace") or None


def _tool_results(exchange: Exchange) -> list[dict[str, Any]]:
    nodes = exchange.get("request_nodes")
    if not isinstance(nodes, list):
        return []
    results = (node.get("tool_result_node") for node in nodes if isinstance(node, dict))
    return [result for result in results if isinstance(result, dict)]


def _text(exchange: Exchange, key: str) -> str:
    value = exchange.get(key)
    return value if isinstance(value, str) else ""


def _identity(exchange: Exchange) -> tuple[str, str, tuple[str, ...]]:
    tools = tuple(str(result.get("tool_use_id")) for result in _tool_results(exchange))
    return _text(exchange, "timestamp"), _text(exchange, "request_message"), tools


def _fullness(exchange: Exchange) -> tuple[bool, bool, bool]:
    return (
        bool(_text(exchange, "response_text")),
        bool(exchange.get("response_nodes")),
        exchange.get("status") == "success",
    )


def _turns(exchanges: Iterable[Exchange]) -> TurnLog:
    kept: dict[tuple[str, str, tuple[str, ...]], Exchange] = {}
    for exchange in sorted(exchanges, key=lambda e: (_text(e, "timestamp"), _text(e, "uuid"))):
        if exchange.get("chat_item_type"):
            continue
        key = _identity(exchange)
        held = kept.get(key)
        if held is None or _fullness(exchange) > _fullness(held):
            kept[key] = exchange
    turns = TurnLog()
    seen_tools: set[str] = set()
    for exchange in kept.values():
        # Tool results answer the previous exchange, so they precede new human text.
        for result in _tool_results(exchange):
            tool_id = result.get("tool_use_id")
            if isinstance(tool_id, str):
                if tool_id in seen_tools:
                    continue
                seen_tools.add(tool_id)
            content = result.get("content")
            turns.add_tool(
                content if isinstance(content, str) else "",
                failed=result.get("is_error") is True,
            )
        turns.add("human", _text(exchange, "request_message"))
        turns.add("assistant", _text(exchange, "response_text"))
    return turns


def _load(store: Path) -> dict[str, list[Exchange]]:
    values, problems = read_store(store, b"exchange:")
    for problem in problems:
        print(f"spindle ingest: augment: partly unreadable {store}: {problem}", file=sys.stderr)
    conversations: dict[str, list[Exchange]] = {}
    for value in values.values():
        try:
            exchange = json.loads(value)
        except (UnicodeDecodeError, json.JSONDecodeError):
            continue
        if not isinstance(exchange, dict):
            continue
        conversation = exchange.get("conversationId")
        if isinstance(conversation, str) and conversation:
            conversations.setdefault(conversation, []).append(exchange)
    return conversations


def parse_augment_vscode(home: Path) -> list[Session]:
    root = AugmentAdapter().vscode_root(home)
    if not root.is_dir():
        return []
    # conversation id -> (exchanges, store, cwd) per workspace that holds it
    found: dict[str, list[tuple[list[Exchange], Path, str | None]]] = {}
    for store in sorted(root.glob("/".join(("*", *_STORE)))):
        cwd = _folder_path(store.parent.parent)
        for conversation, exchanges in _load(store).items():
            found.setdefault(conversation, []).append((exchanges, store, cwd))
    sessions: list[Session] = []
    for conversation, copies in found.items():
        _, store, cwd = max(copies, key=lambda copy: len(copy[0]))
        merged = [exchange for exchanges, _, _ in copies for exchange in exchanges]
        turns = _turns(merged)
        if not turns.has_human():
            continue
        stamps = [_text(exchange, "timestamp") for exchange in merged]
        sessions.append(
            Session(
                agent="augment",
                session_id=conversation,
                cwd=cwd,
                source_path=str(store),
                updated_at=max(stamps) or None,
                turns=tuple(turns.items),
            )
        )
    return sessions
