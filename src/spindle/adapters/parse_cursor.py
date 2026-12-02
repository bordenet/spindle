"""Cursor agent-transcript JSONL (CLI) and IDE state.vscdb composers."""

from __future__ import annotations

import json
from pathlib import Path

from spindle.adapters.cursor import CursorAdapter
from spindle.adapters.parse_cursor_vscdb import parse_cursor_vscdb
from spindle.types import Session, Turn


def _parse_cursor_cli(home: Path) -> list[Session]:
    adapter = CursorAdapter()
    cli_root = adapter.store_roots(home)[-1]
    if not cli_root.is_dir():
        return []
    sessions: list[Session] = []
    for path in sorted(cli_root.rglob("*.jsonl")):
        if "agent-transcripts" not in path.parts:
            continue
        session_id = path.stem
        turns: list[Turn] = []
        seq = 0
        cwd: str | None = None
        for line in path.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line:
                continue
            try:
                row = json.loads(line)
            except json.JSONDecodeError:
                continue
            role = row.get("role") or row.get("type")
            text = row.get("text") or row.get("content")
            if isinstance(text, dict):
                text = text.get("text")
            if role in {"user", "human", 1, "1"} and isinstance(text, str) and text:
                turns.append(Turn(seq=seq, role="human", body=text))
                seq += 1
            elif role in {"assistant", "agent", 2, "2"} and isinstance(text, str) and text:
                turns.append(Turn(seq=seq, role="assistant", body=text))
                seq += 1
            elif role in {"tool", "tool_result"} and isinstance(text, str) and text:
                turns.append(Turn(seq=seq, role="tool", body=text))
                seq += 1
            if isinstance(row.get("cwd"), str):
                cwd = row["cwd"]
        if turns:
            sessions.append(
                Session(
                    agent="cursor",
                    session_id=session_id,
                    cwd=cwd,
                    source_path=str(path),
                    updated_at=None,
                    turns=tuple(turns),
                )
            )
    return sessions


def parse_cursor(home: Path) -> list[Session]:
    """CLI agent-transcripts plus IDE composer bubbles from global state.vscdb."""
    cli = _parse_cursor_cli(home)
    ide = parse_cursor_vscdb(home)
    return cli + ide
