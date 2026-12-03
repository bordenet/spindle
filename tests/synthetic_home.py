"""Build a fake home directory from tests/fixtures/*.json for ingest tests."""

from __future__ import annotations

import json
import re
import sqlite3
from pathlib import Path

from spindle.adapters.cursor import CursorAdapter

_FIXTURES = Path(__file__).resolve().parent / "fixtures"


def _slug(cwd: str) -> str:
    return re.sub(r"[^a-zA-Z0-9]+", "-", cwd).strip("-") or "project"


def _load(agent: str) -> dict[str, object]:
    return json.loads((_FIXTURES / f"{agent}.json").read_text(encoding="utf-8"))


def materialize_claude_code(home: Path, session_id: str = "claude-synth-1") -> Path:
    payload = _load("claude-code")
    cwd = str(payload["cwd"])
    project = home / ".claude" / "projects" / f"-{_slug(cwd.lstrip('/'))}"
    project.mkdir(parents=True, exist_ok=True)
    path = project / f"{session_id}.jsonl"
    lines: list[str] = []
    lines.append(json.dumps({"type": "summary", "cwd": cwd}))
    for signal in payload["signals"]:
        speaker = signal["speaker"]
        text = str(signal["text"])
        if speaker == "human":
            lines.append(
                json.dumps(
                    {
                        "type": "user",
                        "message": {"role": "user", "content": [{"type": "text", "text": text}]},
                    }
                )
            )
        elif speaker == "tool":
            repeat = int(signal.get("repeats", 1))
            for _ in range(repeat):
                block = {"type": "tool_result", "content": text, "is_error": True}
                lines.append(
                    json.dumps({"type": "user", "message": {"role": "user", "content": [block]}})
                )
    lines.append(
        json.dumps(
            {
                "type": "assistant",
                "message": {
                    "role": "assistant",
                    "content": [{"type": "text", "text": "Acknowledged."}],
                },
            }
        )
    )
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path


def materialize_codex(home: Path, session_id: str = "codex-synth-1") -> Path:
    payload = _load("codex")
    cwd = str(payload["cwd"])
    rollout_dir = home / ".codex" / "sessions" / "2026" / "07" / "17"
    rollout_dir.mkdir(parents=True, exist_ok=True)
    path = rollout_dir / f"rollout-{session_id}.jsonl"
    lines: list[str] = []
    lines.append(json.dumps({"type": "session_meta", "payload": {"id": session_id, "cwd": cwd}}))
    for signal in payload["signals"]:
        speaker = signal["speaker"]
        text = str(signal["text"])
        if speaker == "human":
            lines.append(
                json.dumps(
                    {
                        "type": "event_msg",
                        "payload": {"type": "user_message", "message": text},
                    }
                )
            )
            lines.append(
                json.dumps(
                    {
                        "type": "response_item",
                        "payload": {
                            "type": "message",
                            "role": "assistant",
                            "content": "Working on it.",
                        },
                    }
                )
            )
        elif speaker == "tool":
            repeat = int(signal.get("repeats", 1))
            for _ in range(repeat):
                lines.append(
                    json.dumps(
                        {
                            "type": "response_item",
                            "payload": {"type": "function_call_output", "output": text},
                        }
                    )
                )
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path


def materialize_grok_build(home: Path, session_id: str = "grok-synth-1") -> Path:
    payload = _load("grok-build")
    cwd = str(payload["cwd"])
    encoded = f"workspace{cwd.replace('/', '%2F')}"
    session_dir = home / ".grok" / "sessions" / encoded / session_id
    session_dir.mkdir(parents=True, exist_ok=True)
    summary = {
        "info": {"id": session_id, "cwd": cwd},
    }
    (session_dir / "summary.json").write_text(json.dumps(summary), encoding="utf-8")
    lines: list[str] = []
    for signal in payload["signals"]:
        speaker = signal["speaker"]
        text = str(signal["text"])
        if speaker == "human":
            lines.append(json.dumps({"type": "user_message_chunk", "text": text}))
        elif speaker == "tool":
            repeat = int(signal.get("repeats", 1))
            for _ in range(max(1, repeat)):
                lines.append(json.dumps({"type": "tool_call", "output": text}))
    lines.append(json.dumps({"type": "agent_message_chunk", "text": "Done."}))
    (session_dir / "updates.jsonl").write_text("\n".join(lines) + "\n", encoding="utf-8")
    return session_dir / "updates.jsonl"


def materialize_amp(home: Path, thread_id: str = "T-synthetic-amp-1") -> Path:
    payload = _load("amp")
    cwd = str(payload["cwd"])
    threads = home / ".local" / "share" / "amp" / "threads"
    threads.mkdir(parents=True, exist_ok=True)
    path = threads / f"{thread_id}.json"
    messages: list[dict[str, object]] = []
    for signal in payload["signals"]:
        speaker = signal["speaker"]
        text = str(signal["text"])
        if speaker == "human":
            messages.append({"role": "user", "content": [{"type": "text", "text": text}]})
        elif speaker == "tool":
            repeat = int(signal.get("repeats", 1))
            for _ in range(max(1, repeat)):
                messages.append(
                    {
                        "role": "user",
                        "content": [
                            {
                                "type": "tool_result",
                                "run": {
                                    "status": "done",
                                    "result": {
                                        "output": text,
                                        "exitCode": signal.get("exit_code", 0),
                                    },
                                },
                            }
                        ],
                    }
                )
    messages.append(
        {
            "role": "assistant",
            "content": [{"type": "text", "text": "Acknowledged."}],
        }
    )
    thread = {
        "id": thread_id,
        "title": "Synthetic Amp thread",
        "created": 1767337445000,
        "env": {"initial": {"trees": [{"uri": f"file://{cwd}"}]}},
        "messages": messages,
    }
    path.write_text(json.dumps(thread), encoding="utf-8")
    return path


def materialize_augment(home: Path, session_id: str = "augment-synth-1") -> Path:
    payload = _load("augment")
    cwd = str(payload["cwd"])
    project = home / ".augment" / "sessions-v2" / f"--{_slug(cwd)}--"
    project.mkdir(parents=True, exist_ok=True)
    path = project / f"{session_id}.jsonl"
    stamp = "2026-07-17T10:00:00.000Z"
    rows: list[dict[str, object]] = [
        {"type": "session", "version": 3, "id": session_id, "timestamp": stamp, "cwd": cwd}
    ]

    def message(body: dict[str, object]) -> None:
        rows.append({"type": "message", "timestamp": stamp, "message": body})

    for signal in payload["signals"]:
        speaker = signal["speaker"]
        content = [{"type": "text", "text": str(signal["text"])}]
        if speaker == "human":
            message({"role": "user", "content": content})
            message({"role": "assistant", "content": [{"type": "text", "text": "Working."}]})
        elif speaker == "tool":
            if signal["id"] == "behavioral_polling_loop":
                content = [
                    {
                        "type": "text",
                        "text": "Here is the output from terminal 1 (status: running):",
                    }
                ]
            for _ in range(max(1, int(signal.get("repeats", 1)))):
                message(
                    {
                        "role": "toolResult",
                        "content": content,
                        "isError": bool(signal.get("exit_code")),
                        "toolName": "read-process"
                        if signal.get("name") == "wait_agent"
                        else "bash",
                    }
                )
    path.write_text("".join(json.dumps(row) + "\n" for row in rows), encoding="utf-8")
    return path


def materialize_cursor_vscdb(home: Path, composer_id: str = "comp-synthetic-1") -> Path:
    """Build minimal global state.vscdb with composerData and bubbleId rows."""
    payload = _load("cursor")
    cwd = str(payload["cwd"])
    vscdb_path = CursorAdapter().store_roots(home)[0]
    vscdb_path.parent.mkdir(parents=True, exist_ok=True)
    if vscdb_path.exists():
        vscdb_path.unlink()

    headers: list[dict[str, object]] = []
    conn = sqlite3.connect(vscdb_path)
    conn.execute("CREATE TABLE ItemTable (key TEXT UNIQUE ON CONFLICT REPLACE, value BLOB)")
    conn.execute("CREATE TABLE cursorDiskKV (key TEXT UNIQUE ON CONFLICT REPLACE, value BLOB)")

    bubble_index = 0
    for signal in payload["signals"]:
        speaker = signal["speaker"]
        text = str(signal["text"])
        if speaker == "human":
            bubble_id = f"bubble-synth-{bubble_index}"
            bubble_index += 1
            bubble = {"type": 1, "text": text, "bubbleId": bubble_id}
            headers.append({"bubbleId": bubble_id, "type": 1})
            conn.execute(
                "INSERT INTO cursorDiskKV (key, value) VALUES (?, ?)",
                (
                    f"bubbleId:{composer_id}:{bubble_id}",
                    json.dumps(bubble).encode("utf-8"),
                ),
            )
        elif speaker == "tool":
            repeat = int(signal.get("repeats", 1))
            for _rep in range(max(1, repeat)):
                bubble_id = f"bubble-synth-{bubble_index}"
                bubble_index += 1
                bubble = {
                    "type": 2,
                    "text": "",
                    "bubbleId": bubble_id,
                    "toolResults": [{"text": text}],
                }
                headers.append({"bubbleId": bubble_id, "type": 2})
                conn.execute(
                    "INSERT INTO cursorDiskKV (key, value) VALUES (?, ?)",
                    (
                        f"bubbleId:{composer_id}:{bubble_id}",
                        json.dumps(bubble).encode("utf-8"),
                    ),
                )

    composer_data: dict[str, object] = {
        "composerId": composer_id,
        "createdAt": 1767337445000,
        "lastUpdatedAt": 1767337445000,
        "fullConversationHeadersOnly": headers,
        "workspaceProjectDir": cwd,
        "name": "Synthetic IDE composer",
    }
    conn.execute(
        "INSERT INTO cursorDiskKV (key, value) VALUES (?, ?)",
        (
            f"composerData:{composer_id}",
            json.dumps(composer_data).encode("utf-8"),
        ),
    )
    conn.commit()
    conn.close()
    return vscdb_path


def materialize_cursor(home: Path, session_id: str = "cursor-synth-1") -> Path:
    payload = _load("cursor")
    cwd = str(payload["cwd"])
    slug = _slug(cwd)
    transcript_dir = home / ".cursor" / "projects" / slug / "agent-transcripts"
    transcript_dir.mkdir(parents=True, exist_ok=True)
    path = transcript_dir / f"{session_id}.jsonl"
    lines: list[str] = []
    for signal in payload["signals"]:
        speaker = signal["speaker"]
        text = str(signal["text"])
        if speaker == "human":
            lines.append(json.dumps({"role": "user", "text": text, "cwd": cwd}))
        elif speaker == "tool":
            repeat = int(signal.get("repeats", 1))
            for _ in range(max(1, repeat)):
                lines.append(json.dumps({"role": "tool", "text": text}))
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    materialize_cursor_vscdb(home)
    return path


def materialize_all(home: Path) -> None:
    materialize_amp(home)
    materialize_augment(home)
    materialize_claude_code(home)
    materialize_codex(home)
    materialize_grok_build(home)
    materialize_cursor(home)
