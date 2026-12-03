"""Per-agent session parsers. Read-only on agent store paths."""

from __future__ import annotations

import json
from collections.abc import Callable
from pathlib import Path

from spindle.adapters.parse_claude import parse_claude_code
from spindle.adapters.parse_codex import parse_codex
from spindle.types import Session, Turn

Parser = Callable[[Path], list[Session]]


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
    from spindle.adapters.parse_augment import parse_augment

    return {
        "amp": parse_amp,
        "augment": parse_augment,
        "claude-code": parse_claude_code,
        "codex": parse_codex,
        "grok-build": parse_grok_build,
        "cursor": parse_cursor_cli,
    }.get(name)
