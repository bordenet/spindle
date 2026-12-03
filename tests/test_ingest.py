import sqlite3
from pathlib import Path

import pytest

from spindle.adapters.transcript import TurnLog
from spindle.cli import main
from spindle.ingest import persist_sessions, run_ingest, spindle_db_path
from spindle.redact import redact
from spindle.schema import SCHEMA_VERSION, connect
from spindle.score.detect import detect_tool_behavioral
from spindle.types import Session, Turn
from synthetic_home import (
    materialize_all,
    materialize_amp,
    materialize_claude_code,
    materialize_codex,
)


def test_schema_version_and_tables(tmp_path: Path) -> None:
    conn = connect(tmp_path / "t.db")
    version = conn.execute("SELECT value FROM schema_meta WHERE key = 'version'").fetchone()
    assert version is not None
    assert int(version[0]) == SCHEMA_VERSION
    tables = {
        row[0]
        for row in conn.execute("SELECT name FROM sqlite_master WHERE type = 'table'").fetchall()
    }
    assert {"sessions", "turns", "schema_meta", "score_findings"}.issubset(tables)
    conn.close()


def test_redact_strips_api_key_patterns() -> None:
    raw = "prefix sk-ant-api03-abcdefghijklmnopqrstuvwxyz suffix"
    assert "sk-ant-api03-abcdefghijklmnopqrstuvwxyz" not in redact(raw)
    assert "sk-[REDACTED]" in redact(raw)


def test_redact_strips_jwt() -> None:
    token = ".".join(("eyJ" + "a" * 12, "eyJ" + "b" * 12, "c" * 16))
    assert redact(f"token {token} end") == "token [REDACTED-JWT] end"


def test_ingest_synthetic_home(tmp_path: Path) -> None:
    materialize_all(tmp_path)
    assert run_ingest(tmp_path) == 0
    db_path = spindle_db_path(tmp_path)
    assert db_path.is_file()
    conn = sqlite3.connect(db_path)
    session_count = conn.execute("SELECT COUNT(*) FROM sessions").fetchone()[0]
    assert session_count >= 2
    roles = {row[0] for row in conn.execute("SELECT DISTINCT role FROM turns").fetchall()}
    assert "human" in roles
    assert "tool" in roles
    conn.close()


def test_ingest_is_idempotent(tmp_path: Path) -> None:
    materialize_claude_code(tmp_path)
    materialize_codex(tmp_path)
    assert run_ingest(tmp_path, agents=["claude-code", "codex"]) == 0
    conn = sqlite3.connect(spindle_db_path(tmp_path))
    first = conn.execute("SELECT COUNT(*) FROM turns").fetchone()[0]
    conn.close()
    assert run_ingest(tmp_path, agents=["claude-code", "codex"]) == 0
    conn = sqlite3.connect(spindle_db_path(tmp_path))
    second = conn.execute("SELECT COUNT(*) FROM turns").fetchone()[0]
    conn.close()
    assert first == second


def test_redaction_persisted_not_verbatim(tmp_path: Path) -> None:
    materialize_claude_code(tmp_path)
    path = next(tmp_path.rglob("claude-synth-1.jsonl"))
    extra = (
        path.read_text(encoding="utf-8")
        + "\n"
        + __import__("json").dumps(
            {
                "type": "user",
                "message": {
                    "role": "user",
                    "content": [
                        {
                            "type": "text",
                            "text": "use sk-ant-api03-zzzzzzzzzzzzzzzz key",
                        }
                    ],
                },
            }
        )
        + "\n"
    )
    path.write_text(extra, encoding="utf-8")
    assert run_ingest(tmp_path, agents=["claude-code"]) == 0
    conn = sqlite3.connect(spindle_db_path(tmp_path))
    bodies = [row[0] for row in conn.execute("SELECT body FROM turns").fetchall()]
    conn.close()
    joined = "\n".join(bodies)
    assert "sk-ant-api03-zzzzzzzzzzzzzzzz" not in joined
    assert "sk-[REDACTED]" in joined


def test_cli_ingest_with_home(tmp_path: Path) -> None:
    materialize_all(tmp_path)
    assert main(["ingest", "--home", str(tmp_path)]) == 0


def test_amp_ingest_only(tmp_path: Path) -> None:
    materialize_amp(tmp_path)
    assert run_ingest(tmp_path, agents=["amp"]) == 0
    conn = sqlite3.connect(spindle_db_path(tmp_path))
    row = conn.execute("SELECT COUNT(*) FROM sessions WHERE agent = 'amp'").fetchone()
    assert row is not None and row[0] >= 1
    roles = {
        r[0] for r in conn.execute("SELECT DISTINCT role FROM turns WHERE agent = 'amp'").fetchall()
    }
    assert "human" in roles
    assert "tool" in roles
    conn.close()


def test_amp_ingest_all_agents_no_parser_message(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    materialize_all(tmp_path)
    assert main(["ingest", "--home", str(tmp_path)]) == 0
    err = capsys.readouterr().err
    assert "no parser" not in err


def test_amp_ingest_idempotent(tmp_path: Path) -> None:
    materialize_amp(tmp_path)
    assert run_ingest(tmp_path, agents=["amp"]) == 0
    conn = sqlite3.connect(spindle_db_path(tmp_path))
    first = conn.execute("SELECT COUNT(*) FROM turns WHERE agent = 'amp'").fetchone()[0]
    conn.close()
    assert run_ingest(tmp_path, agents=["amp"]) == 0
    conn = sqlite3.connect(spindle_db_path(tmp_path))
    second = conn.execute("SELECT COUNT(*) FROM turns WHERE agent = 'amp'").fetchone()[0]
    conn.close()
    assert first == second


def test_amp_missing_threads_non_fatal(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert run_ingest(tmp_path, agents=["amp"]) == 0
    err = capsys.readouterr().err
    assert "no parser" not in err


def test_connection_settings_and_indexes(tmp_path: Path) -> None:
    conn = connect(tmp_path / "t.db")
    assert conn.execute("PRAGMA secure_delete").fetchone()[0] == 1
    names = {row[0] for row in conn.execute("SELECT name FROM sqlite_master WHERE type = 'index'")}
    assert {"idx_turns_session", "idx_score_findings_turn"} <= names
    conn.close()


def test_cwd_is_redacted_and_odd_ids_persist(tmp_path: Path) -> None:
    conn = connect(tmp_path / "t.db")
    token = "ghp_" + "Ab3" * 12
    session = Session(
        agent="augment",
        session_id="a\udfe2",
        cwd=f"/Users/example/{token}",
        source_path="/Users/example/s\udce9",
        updated_at="2026-07-17\ud800",
        turns=(Turn(seq=0, role="human", body="hi"),),
    )
    assert persist_sessions(conn, [session]) == 1
    cwd, updated_at = conn.execute("SELECT cwd, updated_at FROM sessions").fetchone()
    assert token not in cwd
    assert updated_at == "2026-07-17?"
    conn.close()


def test_rows_from_an_earlier_version_are_reported_not_deleted(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    materialize_codex(tmp_path)
    for _ in range(2):
        assert run_ingest(tmp_path, agents=["codex"]) == 0
    assert "earlier version" not in capsys.readouterr().err
    conn = connect(spindle_db_path(tmp_path))
    conn.execute("DELETE FROM schema_meta WHERE key = 'parser_version'")
    conn.execute(
        "INSERT INTO sessions (agent, session_id, source_path) VALUES ('codex', 'stale', 'x')"
    )
    conn.commit()
    conn.close()
    for _ in range(2):
        assert run_ingest(tmp_path, agents=["codex"]) == 0
        assert "earlier version" in capsys.readouterr().err
    conn = connect(spindle_db_path(tmp_path))
    assert conn.execute("SELECT 1 FROM sessions WHERE session_id = 'stale'").fetchone()
    conn.close()


def test_failed_tool_turns_are_scored() -> None:
    turns = TurnLog()
    turns.add_tool("", failed=True)
    turn = turns.items[0]
    assert turn.tool_result is not None
    assert detect_tool_behavioral(turn.body, status=turn.tool_result.status)
