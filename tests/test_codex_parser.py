import json
from pathlib import Path

import pytest

from spindle.adapters.parse_codex import parse_codex

_STAMP = "2026-07-17T10:00:00.000Z"


@pytest.fixture(autouse=True)
def _no_store_overrides(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("CODEX_HOME", raising=False)


def _row(kind: str, **payload: object) -> dict[str, object]:
    return {"type": kind, "timestamp": _STAMP, "payload": payload}


def _meta(ident: str, source: object = "vscode") -> dict[str, object]:
    return _row("session_meta", id=ident, cwd="/Users/example/demo", source=source)


def _said(role: str, text: str) -> dict[str, object]:
    kind = "output_text" if role == "assistant" else "input_text"
    return _row("response_item", type="message", role=role, content=[{"type": kind, "text": text}])


def _item(text: str) -> dict[str, object]:
    item = {"type": "UserMessage", "content": [{"type": "text", "text": text}]}
    return _row("event_msg", type="item_completed", item=item)


def _output(*chunks: str) -> dict[str, object]:
    blocks = [{"type": "input_text", "text": chunk} for chunk in chunks]
    return _row("response_item", type="custom_tool_call_output", output=blocks)


def _write(home: Path, name: str, rows: list[dict[str, object]]) -> None:
    path = home / ".codex" / "sessions" / "2026" / f"rollout-{name}.jsonl"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(json.dumps(row) + "\n" for row in rows), encoding="utf-8")


def test_item_events_are_the_human_source(tmp_path: Path) -> None:
    reply = '<send_user_message_question_reply>[{"question": "q", "answer": "the blue one"}]'
    reply += "</send_user_message_question_reply>"
    _write(
        tmp_path,
        "a",
        [
            _meta("one"),
            _meta("parent"),
            _said("user", "<environment_context>x</environment_context>"),
            _said("user", "build it"),
            _item("build it"),
            _said("assistant", "Building."),
            _output("Script completed\nOutput:", json.dumps({"exit_code": 2, "output": "bad"})),
            _output("Script completed\nOutput:", json.dumps({"exit_code": 0, "output": "good"})),
            _output("Script failed\nOutput:"),
            _item(reply),
        ],
    )
    (session,) = parse_codex(tmp_path)
    assert session.session_id == "one"
    assert session.updated_at == _STAMP
    assert [t.role for t in session.turns] == [
        "human",
        "assistant",
        "tool",
        "tool",
        "tool",
        "human",
    ]
    assert [t.body.startswith("error: ") for t in session.turns if t.role == "tool"] == [
        True,
        False,
        True,
    ]
    assert [t.body for t in session.turns if t.role == "human"] == ["build it", "the blue one"]


def test_response_items_are_the_fallback_without_injected_text(tmp_path: Path) -> None:
    _write(
        tmp_path,
        "b",
        [
            _meta("two"),
            _said("user", "# AGENTS.md instructions"),
            _said("user", "<turn_aborted>x</turn_aborted>"),
            _said("user", "fix the widget"),
        ],
    )
    (session,) = parse_codex(tmp_path)
    assert [t.body for t in session.turns] == ["fix the widget"]


def test_subagent_and_unattended_rollouts_are_skipped(tmp_path: Path) -> None:
    _write(tmp_path, "c", [_meta("sub", {"subagent": {"other": "review"}}), _item("delegated")])
    _write(tmp_path, "d", [_meta("quiet"), _said("assistant", "alone")])
    assert parse_codex(tmp_path) == []


def test_copies_of_one_id_keep_the_longer(tmp_path: Path) -> None:
    _write(tmp_path, "e", [_meta("dup"), _item("one"), _item("two")])
    _write(tmp_path, "f", [_meta("dup"), _item("one")])
    (session,) = parse_codex(tmp_path)
    assert len(session.turns) == 2
