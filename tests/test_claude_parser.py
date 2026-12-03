import json
from pathlib import Path

import pytest

from spindle.adapters.parse_claude import parse_claude_code

_STAMP = "2026-07-17T10:00:00.000Z"


@pytest.fixture(autouse=True)
def _no_store_overrides(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("CLAUDE_CONFIG_DIR", raising=False)
    monkeypatch.delenv("CLAUDE_CODE_PROJECT_DIR_NAME", raising=False)


def _user(content: object, **fields: object) -> dict[str, object]:
    return {
        "type": "user",
        "timestamp": _STAMP,
        "cwd": "/Users/example/demo",
        "message": {"role": "user", "content": content},
        **fields,
    }


def _write(home: Path, relative: str, rows: list[dict[str, object]]) -> None:
    path = home / ".claude" / "projects" / "-demo" / relative
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(json.dumps(row) + "\n" for row in rows), encoding="utf-8")


def test_only_typed_text_is_human_and_tool_results_are_kept(tmp_path: Path) -> None:
    failed = [{"type": "tool_result", "content": "no widget", "is_error": True}]
    passed = [{"type": "tool_result", "content": [{"type": "text", "text": "ok"}]}]
    human = {"kind": "human"}
    _write(
        tmp_path,
        "s1.jsonl",
        [
            _user("build the widget", origin=human, promptSource="typed"),
            {"type": "assistant", "message": {"content": [{"type": "text", "text": "Sure."}]}},
            _user(failed),
            _user(passed),
            _user("hook text", isMeta=True),
            _user("summary so far", isCompactSummary=True),
            _user("<task-notification>done</task-notification>", origin={"kind": "task"}),
            _user("from another agent", origin={"kind": "peer"}),
            _user("scripted prompt", promptSource="sdk"),
            _user("<local-command-stdout>out</local-command-stdout>"),
            _user("[Request interrupted by user]"),
            _user("<command-name>/x</command-name><command-args></command-args>"),
            _user("<command-name>/x</command-name><command-args>on the demo</command-args>"),
            _user(
                'read <pasted_content id="a1">\nNO. NO.\n</pasted_content id="a1"> please'
                "<system-reminder>injected</system-reminder>",
                origin=human,
            ),
        ],
    )
    (session,) = parse_claude_code(tmp_path)
    assert [(t.role, t.body) for t in session.turns] == [
        ("human", "build the widget"),
        ("assistant", "Sure."),
        ("tool", "error: no widget"),
        ("tool", "ok"),
        ("human", "on the demo"),
        ("human", "read  please"),
    ]
    assert session.cwd == "/Users/example/demo"
    assert session.updated_at == _STAMP


def test_subagent_and_scripted_sessions_are_skipped(tmp_path: Path) -> None:
    _write(tmp_path, "s1/subagents/agent-1.jsonl", [_user("delegated task")])
    _write(tmp_path, "headless.jsonl", [_user("scripted prompt", promptSource="sdk")])
    assert parse_claude_code(tmp_path) == []
