import json
import sqlite3
from pathlib import Path

import pytest

from leveldb_writer import log_file
from spindle.adapters.augment import AugmentAdapter
from spindle.adapters.parse_augment import parse_augment
from spindle.cli import main
from spindle.ingest import spindle_db_path
from synthetic_home import materialize_augment

_STAMP = "2026-07-17T10:00:00.000Z"


@pytest.fixture(autouse=True)
def _no_store_overrides(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("AUGGIE_CODING_AGENT_DIR", raising=False)
    monkeypatch.delenv("AUGMENT_CACHE_DIR", raising=False)


def _text(value: str) -> list[dict[str, str]]:
    return [{"type": "text", "text": value}]


def _message(role: str, **fields: object) -> dict[str, object]:
    return {"type": "message", "timestamp": _STAMP, "message": {"role": role, **fields}}


def _write_v2(home: Path, session_id: str, rows: list[dict[str, object]]) -> Path:
    path = home / ".augment" / "sessions-v2" / "--demo--" / f"{session_id}.jsonl"
    path.parent.mkdir(parents=True, exist_ok=True)
    header = {
        "type": "session",
        "version": 3,
        "id": session_id,
        "timestamp": _STAMP,
        "cwd": "/Users/example/demo",
    }
    path.write_text("".join(json.dumps(row) + "\n" for row in [header, *rows]), encoding="utf-8")
    return path


def _write_legacy(home: Path, session_id: str) -> None:
    root = home / ".augment" / "sessions"
    root.mkdir(parents=True, exist_ok=True)
    ide = {
        "type": 4,
        "ide_state_node": {"workspace_folders": [{"folder_root": "/Users/example/demo"}]},
    }
    result = {"type": 1, "tool_result_node": {"content": "no such widget", "is_error": True}}
    history = [
        {
            "exchange": {
                "request_message": "build the widget",
                "request_nodes": [ide],
                "response_text": "Building.",
            }
        },
        {
            "exchange": {
                "request_message": "",
                "request_nodes": [result],
                "response_text": "It failed.",
            }
        },
    ]
    payload = {"sessionId": session_id, "modified": _STAMP, "chatHistory": history}
    (root / f"{session_id}.json").write_text(json.dumps(payload), encoding="utf-8")


def _exchange(
    uuid: str,
    second: int,
    message: str = "",
    reply: str = "",
    tool: tuple[str, str, bool] | None = None,
    **extra: object,
) -> dict[str, object]:
    nodes: list[dict[str, object]] = []
    if tool is not None:
        ident, content, failed = tool
        result = {"tool_use_id": ident, "content": content, "is_error": failed}
        nodes.append({"type": 1, "tool_result_node": result})
    return {
        "conversationId": "conv-1",
        "uuid": uuid,
        "timestamp": f"2026-07-17T10:00:{second:02d}.000Z",
        "request_message": message,
        "request_nodes": nodes,
        "response_text": reply,
        "status": "success" if reply else "sent",
        **extra,
    }


def _write_vscode(home: Path, workspace: str, exchanges: list[dict[str, object]]) -> None:
    root = AugmentAdapter().vscode_root(home) / workspace
    store = root / "Augment.vscode-augment" / "augment-kv-store"
    store.mkdir(parents=True)
    (root / "workspace.json").write_text(
        json.dumps({"folder": "file:///Users/example/my%20demo"}), encoding="utf-8"
    )
    writes = [
        (number, f"exchange:conv-1:{item['uuid']}".encode(), json.dumps(item).encode())
        for number, item in enumerate(exchanges, start=1)
    ]
    (store / "000001.log").write_bytes(log_file(writes))


def test_v2_keeps_only_typed_text_as_human(tmp_path: Path) -> None:
    skill = '<skill name="demo" location="/Users/example/s">\nbody\n</skill>'
    _write_v2(
        tmp_path,
        "s1",
        [
            {"type": "custom_message", "customType": "session-start-hook-context", "content": "x"},
            {"type": "compaction", "summary": "earlier work"},
            _message("user", content=_text(skill)),
            _message("user", content=_text(skill + "\n\nrun it on the demo")),
            _message(
                "assistant",
                content=[{"type": "thinking", "thinking": "hmm"}, *_text("Running.")],
            ),
        ],
    )
    (session,) = parse_augment(tmp_path)
    assert [(t.role, t.body) for t in session.turns] == [
        ("human", "run it on the demo"),
        ("assistant", "Running."),
    ]
    assert session.agent == "augment"
    assert session.cwd == "/Users/example/demo"
    assert session.updated_at == _STAMP


def test_v2_marks_failed_tools_and_survives_a_partial_line(tmp_path: Path) -> None:
    path = _write_v2(
        tmp_path,
        "s1",
        [
            _message("user", content=_text("go")),
            _message("toolResult", content=_text("exited with code 2"), isError=True),
            _message("toolResult", content=_text("fine"), isError=False),
            _message("bashExecution", output="", exitCode=1),
        ],
    )
    with path.open("a", encoding="utf-8") as handle:
        handle.write('{"type": "mess')
    (session,) = parse_augment(tmp_path)
    assert [t.body for t in session.turns] == [
        "go",
        "error: exited with code 2",
        "fine",
        "error: tool call failed",
    ]


def test_session_nobody_typed_into_is_skipped(tmp_path: Path) -> None:
    _write_v2(tmp_path, "s1", [_message("assistant", content=_text("hello"))])
    assert parse_augment(tmp_path) == []


def test_legacy_session_order_and_cwd(tmp_path: Path) -> None:
    _write_legacy(tmp_path, "old-1")
    (session,) = parse_augment(tmp_path)
    assert [(t.role, t.body) for t in session.turns] == [
        ("human", "build the widget"),
        ("assistant", "Building."),
        ("tool", "error: no such widget"),
        ("assistant", "It failed."),
    ]
    assert session.cwd == "/Users/example/demo"
    assert session.updated_at == _STAMP


def test_same_id_in_both_cli_stores_prefers_v2(tmp_path: Path) -> None:
    _write_legacy(tmp_path, "shared")
    _write_v2(tmp_path, "shared", [_message("user", content=_text("newer copy"))])
    (session,) = parse_augment(tmp_path)
    assert [t.body for t in session.turns] == ["newer copy"]


@pytest.mark.parametrize("fuller", ["--a--", "--z--"])
def test_duplicate_v2_id_keeps_the_fuller_copy(tmp_path: Path, fuller: str) -> None:
    other = "--z--" if fuller == "--a--" else "--a--"
    root = tmp_path / ".augment" / "sessions-v2"
    one = _message("user", content=_text("one"))
    two = _message("user", content=_text("two"))
    for name, rows in ((fuller, [one, two]), (other, [one])):
        source = _write_v2(tmp_path, "dup", rows)
        (root / name).mkdir()
        source.rename(root / name / source.name)
    (session,) = parse_augment(tmp_path)
    assert [t.body for t in session.turns] == ["one", "two"]


def test_vscode_conversation_order_placeholders_and_tools(tmp_path: Path) -> None:
    _write_vscode(
        tmp_path,
        "ws1",
        [
            _exchange("c", 2, tool=("t1", "boom", True), reply="It failed."),
            _exchange("a", 1, message="build it"),
            _exchange("b", 1, message="build it", reply="Building."),
            _exchange("d", 3, reply="summary", chat_item_type="summary-response"),
            _exchange("e", 4, tool=("t1", "boom", True), reply="Retrying."),
            _exchange("f", 5, message="never answered"),
        ],
    )
    (session,) = parse_augment(tmp_path)
    assert [(t.role, t.body) for t in session.turns] == [
        ("human", "build it"),
        ("assistant", "Building."),
        ("tool", "error: boom"),
        ("assistant", "It failed."),
        ("assistant", "Retrying."),
        ("human", "never answered"),
    ]
    assert session.session_id == "conv-1"
    assert session.cwd == "/Users/example/my demo"
    assert session.updated_at == "2026-07-17T10:00:05.000Z"


def test_vscode_conversation_split_across_workspaces_is_merged(tmp_path: Path) -> None:
    _write_vscode(tmp_path, "ws1", [_exchange("a", 1, message="first", reply="ok")])
    _write_vscode(tmp_path, "ws2", [_exchange("b", 2, message="second", reply="ok")])
    (session,) = parse_augment(tmp_path)
    assert [t.body for t in session.turns if t.role == "human"] == ["first", "second"]


def test_vscode_unreadable_file_warns(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    _write_vscode(tmp_path, "ws1", [_exchange("a", 1, message="first")])
    store = AugmentAdapter().vscode_root(tmp_path) / "ws1/Augment.vscode-augment/augment-kv-store"
    (store / "000009.ldb").write_bytes(b"garbage")
    assert len(parse_augment(tmp_path)) == 1
    assert "partly unreadable" in capsys.readouterr().err


def test_lone_surrogate_does_not_stop_ingest(tmp_path: Path) -> None:
    _write_v2(tmp_path, "s1", [_message("user", content=_text("cut \udfe2 here"))])
    assert main(["ingest", "--home", str(tmp_path), "--agent", "augment"]) == 0
    conn = sqlite3.connect(spindle_db_path(tmp_path))
    assert conn.execute("SELECT body FROM turns").fetchone()[0] == "cut ? here"
    conn.close()


def test_store_override(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    materialize_augment(tmp_path / "moved")
    monkeypatch.setenv("AUGMENT_CACHE_DIR", str(tmp_path / "moved" / ".augment"))
    assert len(parse_augment(tmp_path / "empty")) == 1


@pytest.mark.parametrize(("since", "expected"), [("2026-07-01", 1), ("2026-08-01", 0)])
def test_ingest_since_with_zoned_timestamps(tmp_path: Path, since: str, expected: int) -> None:
    materialize_augment(tmp_path)
    assert main(["ingest", "--home", str(tmp_path), "--agent", "augment", "--since", since]) == 0
    conn = sqlite3.connect(spindle_db_path(tmp_path))
    count = conn.execute("SELECT COUNT(*) FROM sessions").fetchone()[0]
    conn.close()
    assert count == expected


def test_only_leading_skill_bodies_are_removed(tmp_path: Path) -> None:
    one = '<skill name="a">\nbody a\n</skill>'
    two = '<skill name="b">\nbody b\n</skill>'
    typed = "NO, the </skill> tag is broken"
    _write_v2(tmp_path, "s1", [_message("user", content=_text(f"{one}\n{two}\n\n{typed}"))])
    _write_vscode(tmp_path, "ws1", [_exchange("a", 1, message=f"{one}\n\nrun it")])
    sessions = {s.session_id: s for s in parse_augment(tmp_path)}
    assert [t.body for t in sessions["s1"].turns] == [typed]
    assert [t.body for t in sessions["conv-1"].turns] == ["run it"]


def test_history_summary_is_not_a_turn(tmp_path: Path) -> None:
    _write_legacy(tmp_path, "old-1")
    path = tmp_path / ".augment" / "sessions" / "old-1.json"
    payload = json.loads(path.read_text(encoding="utf-8"))
    summary = {"isHistorySummary": True, "exchange": {"request_message": "summary"}}
    payload["chatHistory"].insert(0, summary)
    path.write_text(json.dumps(payload), encoding="utf-8")
    (session,) = parse_augment(tmp_path)
    assert "summary" not in [t.body for t in session.turns]


def test_newer_v2_copy_beats_a_longer_older_one(tmp_path: Path) -> None:
    root = tmp_path / ".augment" / "sessions-v2"
    long_old = [_message("user", content=_text("a")), _message("user", content=_text("b"))]
    new = {**_message("user", content=_text("c")), "timestamp": "2026-07-18T10:00:00.000Z"}
    for name, rows in (("--a--", [new]), ("--z--", long_old)):
        source = _write_v2(tmp_path, "dup", rows)
        (root / name).mkdir()
        source.rename(root / name / source.name)
    (session,) = parse_augment(tmp_path)
    assert [t.body for t in session.turns] == ["c"]


def test_cli_copy_beats_vscode_copy(tmp_path: Path) -> None:
    _write_vscode(tmp_path, "ws1", [_exchange("a", 1, message="from the editor")])
    _write_v2(tmp_path, "conv-1", [_message("user", content=_text("from the cli"))])
    (session,) = parse_augment(tmp_path)
    assert [t.body for t in session.turns] == ["from the cli"]


def test_vscode_folder_comes_from_the_largest_copy(tmp_path: Path) -> None:
    _write_vscode(tmp_path, "ws1", [_exchange("a", 1, message="first")])
    _write_vscode(
        tmp_path,
        "ws2",
        [_exchange("b", 2, message="second"), _exchange("c", 3, message="third")],
    )
    larger = AugmentAdapter().vscode_root(tmp_path) / "ws2" / "workspace.json"
    larger.write_text(json.dumps({"folder": "file:///c%3A/work"}), encoding="utf-8")
    (session,) = parse_augment(tmp_path)
    assert session.cwd == "c:/work"


def test_vscode_fuller_exchange_wins_in_either_order(tmp_path: Path) -> None:
    _write_vscode(
        tmp_path,
        "ws1",
        [_exchange("a", 1, message="go", reply="done"), _exchange("b", 1, message="go")],
    )
    (session,) = parse_augment(tmp_path)
    assert [t.body for t in session.turns] == ["go", "done"]


def test_vscode_exchanges_without_timestamps_stay_distinct(tmp_path: Path) -> None:
    items = [_exchange(uuid, 1, message="continue", reply=uuid) for uuid in "abc"]
    for item in items:
        del item["timestamp"]
    _write_vscode(tmp_path, "ws1", items)
    (session,) = parse_augment(tmp_path)
    assert [t.body for t in session.turns if t.role == "human"] == ["continue"] * 3


def test_vscode_links_tool_outcomes_to_recorded_calls(tmp_path: Path) -> None:
    calls = [
        {"tool_use": {"tool_use_id": "shell", "tool_name": "launch-process"}},
        {"tool_use": {"tool_use_id": "file", "tool_name": "view"}},
    ]
    content = "Here are the results from executing the command.\n<return-code>7</return-code>"
    _write_vscode(
        tmp_path,
        "ws1",
        [
            _exchange("a", 1, message="run the build", response_nodes=calls),
            _exchange("b", 2, tool=("shell", content, False)),
            _exchange("c", 3, tool=("file", content, False)),
        ],
    )
    (session,) = parse_augment(tmp_path)
    shell, view = [t.tool_result for t in session.turns if t.role == "tool"]
    assert shell is not None and view is not None
    assert (shell.name, shell.status, shell.exit_code) == ("launch-process", "failure", 7)
    assert (view.name, view.status, view.exit_code) == ("view", "success", None)


def test_vscode_undated_exchanges_without_uuid_use_the_store_key(tmp_path: Path) -> None:
    store = AugmentAdapter().vscode_root(tmp_path) / "ws1/Augment.vscode-augment/augment-kv-store"
    store.mkdir(parents=True)
    writes = []
    for number, reply in enumerate(["first reply", "second reply"], start=1):
        item = _exchange(str(number), 1, message="continue", reply=reply)
        del item["timestamp"]
        del item["uuid"]
        key = f"exchange:conv-1:{number}".encode()
        writes.append((number, key, json.dumps(item).encode()))
    (store / "000001.log").write_bytes(log_file(writes))
    (session,) = parse_augment(tmp_path)
    assert [t.body for t in session.turns] == [
        "continue",
        "first reply",
        "continue",
        "second reply",
    ]


def test_corrupt_records_are_reported(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    legacy = tmp_path / ".augment" / "sessions"
    legacy.mkdir(parents=True)
    (legacy / "bad.json").write_text("{trunc", encoding="utf-8")
    _write_vscode(tmp_path, "ws1", [_exchange("a", 1, message="first")])
    store = AugmentAdapter().vscode_root(tmp_path) / "ws1/Augment.vscode-augment/augment-kv-store"
    (store / "000002.log").write_bytes(log_file([(9, b"exchange:conv-1:x", b"{nope")]))
    assert len(parse_augment(tmp_path)) == 1
    err = capsys.readouterr().err
    assert "cannot read" in err
    assert "skipped 1 undecodable record(s)" in err


def test_cli_override_precedence(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("AUGMENT_CACHE_DIR", str(tmp_path / "cache"))
    monkeypatch.setenv("AUGGIE_CODING_AGENT_DIR", str(tmp_path / "agent"))
    adapter = AugmentAdapter()
    assert adapter.sessions_v2_root(tmp_path).is_relative_to(tmp_path / "agent")
    assert adapter.legacy_root(tmp_path).is_relative_to(tmp_path / "cache")
