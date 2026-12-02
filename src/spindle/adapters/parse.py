"""Per-agent session parsers. Read-only on agent store paths."""

from __future__ import annotations

import json
from collections.abc import Callable
from pathlib import Path

from spindle.adapters.claude_code import ClaudeCodeAdapter
from spindle.adapters.codex import CodexAdapter, iter_rollout_paths
from spindle.types import Session, Turn

Parser = Callable[[Path], list[Session]]


def _text_from_claude_content(content: object) -> str:
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts: list[str] = []
        for block in content:
            if isinstance(block, dict) and block.get("type") == "text":
                text = block.get("text")
                if isinstance(text, str):
                    parts.append(text)
        return "\n".join(parts)
    return ""


def parse_claude_code(home: Path) -> list[Session]:
    adapter = ClaudeCodeAdapter()
    sessions: list[Session] = []
    for root in adapter.store_roots(home):
        if not root.is_dir():
            continue
        for path in sorted(root.rglob("*.jsonl")):
            if path.is_dir():
                continue
            session_id = path.stem
            turns: list[Turn] = []
            cwd: str | None = None
            seq = 0
            for line in path.read_text(encoding="utf-8").splitlines():
                line = line.strip()
                if not line:
                    continue
                try:
                    row = json.loads(line)
                except json.JSONDecodeError:
                    continue
                kind = row.get("type")
                if kind == "summary" and isinstance(row.get("cwd"), str):
                    cwd = row["cwd"]
                elif kind == "user":
                    msg = row.get("message", {})
                    body = _text_from_claude_content(msg.get("content"))
                    if body:
                        turns.append(Turn(seq=seq, role="human", body=body))
                        seq += 1
                elif kind == "assistant":
                    msg = row.get("message", {})
                    body = _text_from_claude_content(msg.get("content"))
                    if body:
                        turns.append(Turn(seq=seq, role="assistant", body=body))
                        seq += 1
                elif kind in {"tool_result", "tool-output"}:
                    content = row.get("content") or row.get("tool_result", {}).get("content")
                    if isinstance(content, str) and content:
                        turns.append(Turn(seq=seq, role="tool", body=content))
                        seq += 1
                    elif isinstance(content, list):
                        body = _text_from_claude_content(content)
                        if body:
                            turns.append(Turn(seq=seq, role="tool", body=body))
                            seq += 1
            if turns:
                sessions.append(
                    Session(
                        agent="claude-code",
                        session_id=session_id,
                        cwd=cwd,
                        source_path=str(path),
                        updated_at=None,
                        turns=tuple(turns),
                    )
                )
    return sessions


def _codex_message_text(payload: dict[str, object]) -> str:
    content = payload.get("content")
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts: list[str] = []
        for block in content:
            if isinstance(block, dict):
                if block.get("type") in {"input_text", "output_text", "text"}:
                    text = block.get("text") or block.get("content")
                    if isinstance(text, str):
                        parts.append(text)
        return "\n".join(parts)
    return ""


def parse_codex(home: Path) -> list[Session]:
    sessions: list[Session] = []
    for path in iter_rollout_paths(CodexAdapter(), home):
        session_id: str | None = None
        cwd: str | None = None
        turns: list[Turn] = []
        seq = 0
        for line in path.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line:
                continue
            try:
                row = json.loads(line)
            except json.JSONDecodeError:
                continue
            payload_key = row.get("type")
            payload = row.get("payload")
            if not isinstance(payload, dict):
                continue
            if payload_key == "session_meta":
                session_id = str(payload.get("id") or payload.get("thread_id") or path.stem)
                cwd_val = payload.get("cwd")
                if isinstance(cwd_val, str):
                    cwd = cwd_val
                continue
            if payload_key == "event_msg":
                inner = payload.get("type")
                if inner == "user_message":
                    msg = payload.get("message")
                    if isinstance(msg, str) and msg:
                        turns.append(Turn(seq=seq, role="human", body=msg))
                        seq += 1
                continue
            if payload_key == "response_item":
                item_type = payload.get("type")
                if item_type == "message":
                    role = payload.get("role")
                    body = _codex_message_text(payload)
                    if body and role == "assistant":
                        turns.append(Turn(seq=seq, role="assistant", body=body))
                        seq += 1
                elif item_type == "function_call_output":
                    output = payload.get("output") or payload.get("content")
                    if isinstance(output, str) and output:
                        turns.append(Turn(seq=seq, role="tool", body=output))
                        seq += 1
        sid = session_id or path.stem.removeprefix("rollout-")
        if turns:
            sessions.append(
                Session(
                    agent="codex",
                    session_id=sid,
                    cwd=cwd,
                    source_path=str(path),
                    updated_at=None,
                    turns=tuple(turns),
                )
            )
    return sessions


def parse_grok_build(home: Path) -> list[Session]:
    from spindle.adapters.grok_build import GrokBuildAdapter

    root = GrokBuildAdapter().store_roots(home)[0]
    if not root.is_dir():
        return []
    sessions: list[Session] = []
    for updates in root.rglob("updates.jsonl"):
        session_id = updates.parent.name
        cwd: str | None = None
        summary = updates.parent / "summary.json"
        if summary.is_file():
            try:
                meta = json.loads(summary.read_text(encoding="utf-8"))
                info = meta.get("info", {})
                if isinstance(info, dict):
                    cwd = info.get("cwd") if isinstance(info.get("cwd"), str) else None
                    session_id = str(info.get("id") or session_id)
            except json.JSONDecodeError:
                pass
        turns: list[Turn] = []
        seq = 0
        for line in updates.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line:
                continue
            try:
                row = json.loads(line)
            except json.JSONDecodeError:
                continue
            kind = row.get("type")
            if kind == "user_message_chunk":
                text = row.get("text") or row.get("content")
                if isinstance(text, str) and text:
                    turns.append(Turn(seq=seq, role="human", body=text))
                    seq += 1
            elif kind == "agent_message_chunk":
                text = row.get("text") or row.get("content")
                if isinstance(text, str) and text:
                    turns.append(Turn(seq=seq, role="assistant", body=text))
                    seq += 1
            elif kind == "tool_call":
                output = row.get("output") or row.get("result")
                if isinstance(output, str) and output:
                    turns.append(Turn(seq=seq, role="tool", body=output))
                    seq += 1
        if turns:
            sessions.append(
                Session(
                    agent="grok-build",
                    session_id=session_id,
                    cwd=cwd,
                    source_path=str(updates),
                    updated_at=None,
                    turns=tuple(turns),
                )
            )
    return sessions


def parse_cursor_cli(home: Path) -> list[Session]:
    from spindle.adapters.parse_cursor import parse_cursor

    return parse_cursor(home)


def parser_for(name: str) -> Parser | None:
    from spindle.adapters.parse_amp import parse_amp

    return {
        "amp": parse_amp,
        "claude-code": parse_claude_code,
        "codex": parse_codex,
        "grok-build": parse_grok_build,
        "cursor": parse_cursor_cli,
    }.get(name)
