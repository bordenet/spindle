"""Cursor IDE state.vscdb ingest."""

import sqlite3
from pathlib import Path

import pytest

from spindle.ingest import run_ingest, spindle_db_path
from synthetic_home import (
    materialize_cursor,
    materialize_cursor_vscdb,
)


def test_cursor_ide_session_source_path(tmp_path: Path) -> None:
    materialize_cursor_vscdb(tmp_path)
    assert run_ingest(tmp_path, agents=["cursor"]) == 0
    conn = sqlite3.connect(spindle_db_path(tmp_path))
    row = conn.execute(
        "SELECT session_id, source_path FROM sessions WHERE agent = 'cursor'"
    ).fetchone()
    assert row is not None
    assert row[0] == "comp-synthetic-1"
    assert row[1].endswith("state.vscdb/comp-synthetic-1")
    roles = {r[0] for r in conn.execute("SELECT DISTINCT role FROM turns").fetchall()}
    assert "human" in roles
    assert "tool" in roles
    conn.close()


def test_cursor_cli_and_ide_distinct_session_ids(tmp_path: Path) -> None:
    materialize_cursor(tmp_path)
    assert run_ingest(tmp_path, agents=["cursor"]) == 0
    conn = sqlite3.connect(spindle_db_path(tmp_path))
    ids = {
        row[0]
        for row in conn.execute("SELECT session_id FROM sessions WHERE agent = 'cursor'").fetchall()
    }
    assert ids == {"cursor-synth-1", "comp-synthetic-1"}
    conn.close()


def test_cursor_vscdb_missing_non_fatal(tmp_path: Path) -> None:
    materialize_cursor(tmp_path)
    vscdb = materialize_cursor_vscdb(tmp_path)
    vscdb.unlink()
    assert run_ingest(tmp_path, agents=["cursor"]) == 0
    conn = sqlite3.connect(spindle_db_path(tmp_path))
    count = conn.execute("SELECT COUNT(*) FROM sessions WHERE agent = 'cursor'").fetchone()[0]
    assert count == 1
    conn.close()


def test_cursor_vscdb_corrupt_non_fatal(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    materialize_cursor_vscdb(tmp_path)
    vscdb = materialize_cursor_vscdb(tmp_path)
    vscdb.write_bytes(b"not a sqlite database")
    code = run_ingest(tmp_path, agents=["cursor"])
    assert code == 0
    err = capsys.readouterr().err
    assert "unreadable" in err or code == 0
    conn = sqlite3.connect(spindle_db_path(tmp_path))
    assert conn.execute("SELECT COUNT(*) FROM sessions WHERE agent = 'cursor'").fetchone()[0] == 0
    conn.close()


def test_cursor_vscdb_idempotent(tmp_path: Path) -> None:
    materialize_cursor_vscdb(tmp_path)
    assert run_ingest(tmp_path, agents=["cursor"]) == 0
    conn = sqlite3.connect(spindle_db_path(tmp_path))
    first = conn.execute("SELECT COUNT(*) FROM turns WHERE agent = 'cursor'").fetchone()[0]
    conn.close()
    assert run_ingest(tmp_path, agents=["cursor"]) == 0
    conn = sqlite3.connect(spindle_db_path(tmp_path))
    second = conn.execute("SELECT COUNT(*) FROM turns WHERE agent = 'cursor'").fetchone()[0]
    conn.close()
    assert first == second
