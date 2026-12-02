"""Amp legacy local thread JSON (one file per thread under amp/threads)."""

from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path

from spindle.adapters.amp import AmpAdapter
from spindle.types import Session, Turn


def _file_uri_path(uri: str) -> str | None:
    if not uri.startswith("file://"):
        return None
    path = uri[len("file://") :]
    if not path:
        return None
    if not path.startswith("/"):
        return "/" + path
    # file:///C:/work on Windows
    if len(path) >= 3 and path[2] == ":" and path[1].isalpha():
        return path[1:]
    return path


def _text_blocks(content: object) -> str:
    if isinstance(content, str):
        return content
    if not isinstance(content, list):
        return ""
    parts: list[str] = []
    for block in content:
        if isinstance(block, dict) and block.get("type") == "text":
            text = block.get("text")
            if isinstance(text, str) and text:
                parts.append(text)
    return "\n".join(parts)


def _tool_outputs(content: object) -> list[str]:
    if not isinstance(content, list):
        return []
    out: list[str] = []
    for block in content:
        if not isinstance(block, dict) or block.get("type") != "tool_result":
            continue
        run = block.get("run")
        if not isinstance(run, dict):
            continue
        body = ""
        result = run.get("result")
        if isinstance(result, str):
            body = result
        elif isinstance(result, dict):
            output = result.get("output")
            if isinstance(output, str):
                body = output
        if not body:
            err = run.get("error")
            if isinstance(err, str):
                body = err
            elif isinstance(err, dict):
                msg = err.get("message")
                if isinstance(msg, str):
                    body = msg
        body = body.strip()
        if body:
            out.append(body)
    return out


def _created_iso(created: object) -> tuple[str | None, datetime | None]:
    if isinstance(created, (int, float)):
        ts = float(created)
    elif isinstance(created, str) and created.strip():
        try:
            ts = float(created)
        except ValueError:
            return None, None
    else:
        return None, None
    # Amp uses Unix milliseconds in legacy thread files.
    if ts > 1e12:
        ts /= 1000.0
    dt = datetime.fromtimestamp(ts, tz=UTC)
    return dt.isoformat(), dt


def _parse_thread(path: Path) -> Session | None:
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None
    if not isinstance(payload, dict):
        return None
    session_id = payload.get("id")
    if not isinstance(session_id, str) or not session_id:
        return None
    updated_at, _ = _created_iso(payload.get("created"))
    if updated_at is None:
        return None
    messages = payload.get("messages")
    if not isinstance(messages, list):
        return None

    cwd: str | None = None
    env = payload.get("env")
    if isinstance(env, dict):
        initial = env.get("initial")
        if isinstance(initial, dict):
            trees = initial.get("trees")
            if isinstance(trees, list) and trees:
                first = trees[0]
                if isinstance(first, dict):
                    uri = first.get("uri")
                    if isinstance(uri, str):
                        cwd = _file_uri_path(uri)

    turns: list[Turn] = []
    seq = 0
    for item in messages:
        if not isinstance(item, dict):
            continue
        role = item.get("role")
        content = item.get("content")
        if role == "user":
            body = _text_blocks(content)
            if body:
                turns.append(Turn(seq=seq, role="human", body=body))
                seq += 1
        elif role == "assistant":
            body = _text_blocks(content)
            if body:
                turns.append(Turn(seq=seq, role="assistant", body=body))
                seq += 1
        for tool_body in _tool_outputs(content):
            turns.append(Turn(seq=seq, role="tool", body=tool_body))
            seq += 1

    if not turns:
        return None
    return Session(
        agent="amp",
        session_id=session_id,
        cwd=cwd,
        source_path=str(path),
        updated_at=updated_at,
        turns=tuple(turns),
    )


def parse_amp(home: Path) -> list[Session]:
    adapter = AmpAdapter()
    sessions: list[Session] = []
    for root in adapter.store_roots(home):
        if not root.is_dir():
            continue
        for path in sorted(root.glob("*.json")):
            session = _parse_thread(path)
            if session is not None:
                sessions.append(session)
    return sessions
