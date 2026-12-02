"""Cursor IDE global state.vscdb composer / bubble ingest."""

from __future__ import annotations

import json
import sqlite3
import sys
from datetime import UTC, datetime
from pathlib import Path

from spindle.adapters.cursor import CursorAdapter
from spindle.types import Session, Turn


def _vscdb_path(home: Path) -> Path:
    return CursorAdapter().store_roots(home)[0]


def _connect_readonly(path: Path) -> sqlite3.Connection | None:
    if not path.is_file() or path.stat().st_size == 0:
        return None
    uri = f"file:{path.as_posix()}?mode=ro"
    try:
        return sqlite3.connect(uri, uri=True)
    except sqlite3.Error:
        try:
            return sqlite3.connect(path)
        except sqlite3.Error:
            return None


def _json_blob(raw: object) -> dict[str, object] | None:
    if raw is None:
        return None
    if isinstance(raw, bytes):
        try:
            text = raw.decode("utf-8")
        except UnicodeDecodeError:
            return None
    elif isinstance(raw, str):
        text = raw
    else:
        return None
    try:
        parsed = json.loads(text)
    except json.JSONDecodeError:
        return None
    return parsed if isinstance(parsed, dict) else None


def _ms_iso(value: object) -> str | None:
    if isinstance(value, (int, float)) and value > 0:
        return datetime.fromtimestamp(value / 1000.0, tz=UTC).isoformat()
    return None


def _tool_text_from_bubble(bubble: dict[str, object]) -> str | None:
    tool_results = bubble.get("toolResults")
    if not isinstance(tool_results, list):
        return None
    parts: list[str] = []
    for item in tool_results:
        if isinstance(item, dict):
            text = item.get("text") or item.get("content") or item.get("output")
            if isinstance(text, str) and text.strip():
                parts.append(text.strip())
        elif isinstance(item, str) and item.strip():
            parts.append(item.strip())
    if not parts:
        return None
    return "\n".join(parts)


def _append_bubble_turns(bubble: dict[str, object], seq: int) -> tuple[list[Turn], int]:
    turns: list[Turn] = []
    tool_body = _tool_text_from_bubble(bubble)
    if tool_body:
        turns.append(Turn(seq=seq, role="tool", body=tool_body))
        seq += 1
        return turns, seq

    bubble_type = bubble.get("type")
    text = bubble.get("text")
    if not isinstance(text, str) or not text.strip():
        return turns, seq
    body = text.strip()
    if bubble_type in {1, "1"}:
        turns.append(Turn(seq=seq, role="human", body=body))
        seq += 1
    elif bubble_type in {2, "2"}:
        turns.append(Turn(seq=seq, role="assistant", body=body))
        seq += 1
    return turns, seq


def _load_bubble(
    conn: sqlite3.Connection, composer_id: str, bubble_id: str
) -> dict[str, object] | None:
    key = f"bubbleId:{composer_id}:{bubble_id}"
    row = conn.execute("SELECT value FROM cursorDiskKV WHERE key = ?", (key,)).fetchone()
    if row is None:
        return None
    return _json_blob(row[0])


def _composer_ids(conn: sqlite3.Connection) -> list[str]:
    rows = conn.execute(
        "SELECT key FROM cursorDiskKV WHERE key LIKE 'composerData:%' ORDER BY key"
    ).fetchall()
    out: list[str] = []
    for (key,) in rows:
        if not isinstance(key, str) or not key.startswith("composerData:"):
            continue
        composer_id = key.removeprefix("composerData:")
        if composer_id:
            out.append(composer_id)
    return out


def _session_from_composer(
    conn: sqlite3.Connection, composer_id: str, vscdb: Path
) -> Session | None:
    row = conn.execute(
        "SELECT value FROM cursorDiskKV WHERE key = ?",
        (f"composerData:{composer_id}",),
    ).fetchone()
    if row is None:
        return None
    header = _json_blob(row[0])
    if header is None:
        return None

    cwd_val = header.get("workspaceProjectDir")
    cwd = cwd_val if isinstance(cwd_val, str) and cwd_val else None
    updated = _ms_iso(header.get("lastUpdatedAt")) or _ms_iso(header.get("createdAt"))

    headers_only = header.get("fullConversationHeadersOnly")
    turns: list[Turn] = []
    seq = 0

    if isinstance(headers_only, list) and headers_only:
        for entry in headers_only:
            if not isinstance(entry, dict):
                continue
            bubble_id = entry.get("bubbleId")
            if not isinstance(bubble_id, str):
                continue
            bubble = _load_bubble(conn, composer_id, bubble_id)
            if bubble is None:
                entry_type = entry.get("type")
                if entry_type in {1, "1"} and isinstance(entry.get("text"), str):
                    bubble = {"type": 1, "text": entry["text"]}
                elif entry_type in {2, "2"} and isinstance(entry.get("text"), str):
                    bubble = {"type": 2, "text": entry["text"]}
                else:
                    continue
            new_turns, seq = _append_bubble_turns(bubble, seq)
            turns.extend(new_turns)
    else:
        prefix = f"bubbleId:{composer_id}:"
        rows = conn.execute(
            "SELECT key, value FROM cursorDiskKV WHERE key LIKE ? ORDER BY key",
            (prefix + "%",),
        ).fetchall()
        for _key, raw in rows:
            bubble = _json_blob(raw)
            if bubble is None:
                continue
            new_turns, seq = _append_bubble_turns(bubble, seq)
            turns.extend(new_turns)

    if not turns:
        return None

    source_path = f"{vscdb}/{composer_id}"
    return Session(
        agent="cursor",
        session_id=composer_id,
        cwd=cwd,
        source_path=source_path,
        updated_at=updated,
        turns=tuple(turns),
    )


def parse_cursor_vscdb(home: Path) -> list[Session]:
    """Parse IDE composer sessions from global state.vscdb. Non-fatal on missing DB."""
    vscdb = _vscdb_path(home)
    if not vscdb.is_file():
        return []
    conn = _connect_readonly(vscdb)
    if conn is None:
        print(
            "spindle ingest: cursor: state.vscdb unreadable (skipped IDE composers)",
            file=sys.stderr,
        )
        return []

    sessions: list[Session] = []
    try:
        try:
            conn.execute("SELECT 1 FROM cursorDiskKV LIMIT 1")
        except sqlite3.Error:
            print(
                "spindle ingest: cursor: state.vscdb unreadable (skipped IDE composers)",
                file=sys.stderr,
            )
            return []
        for composer_id in _composer_ids(conn):
            session = _session_from_composer(conn, composer_id, vscdb)
            if session is not None:
                sessions.append(session)
    finally:
        conn.close()
    return sessions
