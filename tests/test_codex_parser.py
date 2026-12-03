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
    _write(tmp_path, "e", [_meta("dup"), _item("one")])
    _write(tmp_path, "f", [_meta("dup"), _item("one"), _item("two")])
    (session,) = parse_codex(tmp_path)
    assert len(session.turns) == 2


def _event(text: str) -> dict[str, object]:
    return _row("event_msg", type="user_message", message=text)


def _humans(home: Path) -> list[str]:
    (session,) = parse_codex(home)
    return [t.body for t in session.turns if t.role == "human"]


@pytest.mark.parametrize(
    ("rows", "expected"),
    [
        # An older session resumed under a newer Codex.
        ([_event("old 1"), _event("old 2"), _item("new")], ["old 1", "old 2", "new"]),
        ([_said("user", "oldest"), _event("newer")], ["oldest", "newer"]),
        ([_event("go"), _said("assistant", "Working."), _item("go")], ["go", "go"]),
        ([_event("go"), _event("go"), _item("go")], ["go", "go"]),
        (
            [
                _said("user", "old"),
                _event("old"),
                _said("user", "new"),
                _item("new"),
            ],
            ["old", "new"],
        ),
        # Lesser records after the reliable source begins are not typed input.
        ([_event("typed"), _said("user", "context")], ["typed"]),
        ([_item("typed"), _event("echo, reworded")], ["typed"]),
        # The same text typed twice stays twice.
        (
            [_said("user", "go"), _item("go"), _said("user", "go"), _item("go")],
            ["go", "go"],
        ),
    ],
)
def test_human_sources_in_one_file(
    tmp_path: Path, rows: list[dict[str, object]], expected: list[str]
) -> None:
    _write(tmp_path, "m", [_meta("mixed"), *rows])
    assert _humans(tmp_path) == expected


def test_fallback_keeps_messages_that_start_with_a_tag(tmp_path: Path) -> None:
    blocks = [
        {"type": "input_text", "text": '<image name="shot">'},
        {"type": "input_text", "text": "</image>"},
        {"type": "input_text", "text": "what is wrong here"},
    ]
    _write(
        tmp_path,
        "t",
        [
            _meta("tags"),
            _said("user", "<div> does not render, fix it"),
            _row("response_item", type="message", role="user", content=blocks),
        ],
    )
    assert _humans(tmp_path) == ["<div> does not render, fix it", "what is wrong here"]


def test_legacy_codex_output_content_field(tmp_path: Path) -> None:
    _write(
        tmp_path,
        "legacy",
        [
            _meta("legacy"),
            _event("go"),
            _row(
                "response_item",
                type="message",
                role="assistant",
                content=[{"type": "output_text", "content": "Working."}],
            ),
        ],
    )
    (session,) = parse_codex(tmp_path)
    assert [t.body for t in session.turns] == ["go", "Working."]


def test_error_flag_and_oversized_numbers(tmp_path: Path) -> None:
    huge = '{"n": ' + "7" * 5000 + "}"
    _write(
        tmp_path,
        "n",
        [
            _meta("odd"),
            _item("go"),
            _output(json.dumps({"isError": True, "content": []})),
            _output(huge),
        ],
    )
    (session,) = parse_codex(tmp_path)
    assert [t.body.startswith("error: ") for t in session.turns if t.role == "tool"] == [
        True,
        False,
    ]


def test_standalone_stdout_json_is_not_a_codex_exit_status(tmp_path: Path) -> None:
    _write(
        tmp_path, "stdout", [_meta("stdout"), _item("read the fixture"), _output('{"exit_code":7}')]
    )
    (session,) = parse_codex(tmp_path)
    assert session.turns[1].body == '{"exit_code":7}'


def test_unicode_line_separators_do_not_split_rows(tmp_path: Path) -> None:
    path = tmp_path / ".codex" / "sessions" / "rollout-u.jsonl"
    path.parent.mkdir(parents=True)
    rows = [_meta("sep"), _item("NO wrong\u2028fix\u0085it")]
    text = "".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows)
    path.write_text(text, encoding="utf-8")
    assert _humans(tmp_path) == ["NO wrong\u2028fix\u0085it"]


def test_skipped_rollouts_are_counted(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    _write(tmp_path, "c", [_meta("sub", {"subagent": {"other": "review"}}), _item("delegated")])
    _write(tmp_path, "d", [_meta("quiet"), _said("assistant", "alone")])
    parse_codex(tmp_path)
    err = capsys.readouterr().err
    assert "1 subagent rollout(s)" in err
    assert "1 rollout(s) with no typed turn" in err
