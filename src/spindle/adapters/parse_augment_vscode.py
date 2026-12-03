"""Augment VS Code extension conversations from each workspace's LevelDB.

Records are ``exchange:<conversation>:<uuid>`` JSON values. The extension keeps
an unanswered ``sent`` placeholder next to the finished exchange with the same
timestamp; only the fuller of the two is used. Checkpoint delimiters and
generated summaries are not turns.
"""

from __future__ import annotations

import json
from collections.abc import Iterable
from pathlib import Path
from typing import Any

from spindle.adapters.augment import AugmentAdapter
from spindle.adapters.augment_tools import tool_names
from spindle.adapters.leveldb import read_store
from spindle.adapters.transcript import (
    TurnLog,
    file_uri_path,
    report_skips,
    tool_result_nodes,
    warn,
)
from spindle.types import Session

_STORE = ("Augment.vscode-augment", "augment-kv-store")

Exchange = dict[str, Any]
Entry = tuple[bytes, Exchange]


def _folder_path(workspace: Path) -> str | None:
    try:
        payload = json.loads((workspace / "workspace.json").read_text(encoding="utf-8"))
    except (OSError, ValueError, RecursionError):
        return None
    return file_uri_path(payload.get("folder")) if isinstance(payload, dict) else None


def _tool_results(exchange: Exchange) -> list[dict[str, Any]]:
    return tool_result_nodes(exchange.get("request_nodes"))


def _text(exchange: Exchange, key: str) -> str:
    value = exchange.get(key)
    return value if isinstance(value, str) else ""


def _identity(key: bytes, exchange: Exchange) -> tuple[str | bytes, str, tuple[str, ...]]:
    tools = tuple(str(result.get("tool_use_id")) for result in _tool_results(exchange))
    # Without a timestamp nothing shows two records to be one exchange.
    stamp = _text(exchange, "timestamp") or key
    return stamp, _text(exchange, "request_message"), tools


def _fullness(exchange: Exchange) -> tuple[bool, bool, bool]:
    return (
        bool(_text(exchange, "response_text")),
        bool(exchange.get("response_nodes")),
        exchange.get("status") == "success",
    )


def _turns(entries: Iterable[Entry]) -> TurnLog:
    kept: dict[tuple[str | bytes, str, tuple[str, ...]], Exchange] = {}
    for store_key, exchange in sorted(
        entries, key=lambda entry: (_text(entry[1], "timestamp"), entry[0])
    ):
        if exchange.get("chat_item_type"):
            continue
        key = _identity(store_key, exchange)
        held = kept.get(key)
        if held is None or _fullness(exchange) > _fullness(held):
            kept[key] = exchange
    turns = TurnLog()
    names = tool_names(kept.values())
    seen_tools: set[str] = set()
    for exchange in kept.values():
        fresh: list[dict[str, Any]] = []
        for result in _tool_results(exchange):
            tool_id = result.get("tool_use_id")
            if isinstance(tool_id, str):
                if tool_id in seen_tools:
                    continue
                seen_tools.add(tool_id)
            fresh.append(result)
        turns.add_exchange(
            fresh, exchange.get("request_message"), exchange.get("response_text"), names
        )
    return turns


def _load(store: Path) -> dict[str, list[Entry]]:
    values, problems = read_store(store, b"exchange:")
    for problem in problems:
        warn("augment", f"partly unreadable {store}: {problem}")
    conversations: dict[str, list[Entry]] = {}
    undecodable = 0
    for key, value in values.items():
        try:
            exchange = json.loads(value)
        except (ValueError, RecursionError):
            undecodable += 1
            continue
        if not isinstance(exchange, dict):
            continue
        conversation = exchange.get("conversationId")
        if isinstance(conversation, str) and conversation:
            conversations.setdefault(conversation, []).append((key, exchange))
    if undecodable:
        warn("augment", f"skipped {undecodable} undecodable record(s) in {store}")
    return conversations


def parse_augment_vscode(home: Path) -> list[Session]:
    root = AugmentAdapter().vscode_root(home)
    if not root.is_dir():
        return []
    # conversation id -> (exchanges, store, cwd) per workspace that holds it
    found: dict[str, list[tuple[list[Entry], Path, str | None]]] = {}
    for store in sorted(root.glob("/".join(("*", *_STORE)))):
        cwd = _folder_path(store.parent.parent)
        for conversation, exchanges in _load(store).items():
            found.setdefault(conversation, []).append((exchanges, store, cwd))
    sessions: list[Session] = []
    untyped = 0
    for conversation, copies in found.items():
        _, store, cwd = max(copies, key=lambda copy: len(copy[0]))
        merged = [exchange for exchanges, _, _ in copies for exchange in exchanges]
        turns = _turns(merged)
        if not turns.has_human():
            untyped += 1
            continue
        stamps = [_text(exchange, "timestamp") for _, exchange in merged]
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
    report_skips("augment", {"VS Code conversation(s) with no typed turn": untyped})
    return sessions
