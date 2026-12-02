import sqlite3
from pathlib import Path

from spindle.cli import main
from spindle.ingest import run_ingest, spindle_db_path
from spindle.schema import SCHEMA_VERSION, connect
from spindle.score.run import run_score
from synthetic_home import materialize_all, materialize_codex


def test_schema_v2_includes_score_findings(tmp_path: Path) -> None:
    conn = connect(tmp_path / "t.db")
    assert SCHEMA_VERSION == 2
    tables = {
        row[0]
        for row in conn.execute("SELECT name FROM sqlite_master WHERE type = 'table'").fetchall()
    }
    assert "score_findings" in tables
    conn.close()


def test_migrate_v1_database(tmp_path: Path) -> None:
    legacy = tmp_path / "legacy.db"
    db = sqlite3.Connection(str(legacy))
    db.execute("PRAGMA foreign_keys = ON")
    db.executescript(
        """
        CREATE TABLE schema_meta (key TEXT PRIMARY KEY, value TEXT NOT NULL);
        INSERT INTO schema_meta VALUES ('version', '1');
        CREATE TABLE sessions (
            agent TEXT NOT NULL,
            session_id TEXT NOT NULL,
            cwd TEXT,
            source_path TEXT NOT NULL,
            updated_at TEXT,
            PRIMARY KEY (agent, session_id)
        );
        CREATE TABLE turns (
            agent TEXT NOT NULL,
            session_id TEXT NOT NULL,
            turn_id TEXT NOT NULL,
            seq INTEGER NOT NULL,
            role TEXT NOT NULL,
            body TEXT NOT NULL,
            PRIMARY KEY (turn_id)
        );
        """
    )
    db.commit()
    db.close()
    conn = connect(legacy)
    version = conn.execute("SELECT value FROM schema_meta WHERE key = 'version'").fetchone()
    assert int(version[0]) == 2
    assert (
        conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name='score_findings'"
        ).fetchone()
        is not None
    )
    conn.close()


def test_score_synthetic_home(tmp_path: Path) -> None:
    materialize_all(tmp_path)
    assert run_ingest(tmp_path) == 0
    assert run_score(tmp_path) == 0
    conn = sqlite3.connect(spindle_db_path(tmp_path))
    kinds = {
        row[0] for row in conn.execute("SELECT DISTINCT signal_kind FROM score_findings").fetchall()
    }
    tool_rows = conn.execute(
        "SELECT category FROM score_findings WHERE signal_kind = 'tool_error'"
    ).fetchall()
    conn.close()
    assert "profanity_hard" in kinds
    assert "tool_error" in kinds
    assert "polling_loop" in kinds
    assert "corrective_turn" in kinds
    assert tool_rows
    assert all(row[0] == "behavioral" for row in tool_rows)


def test_score_finding_ids_stable(tmp_path: Path) -> None:
    materialize_codex(tmp_path)
    assert run_ingest(tmp_path, agents=["codex"]) == 0
    assert run_score(tmp_path) == 0
    conn = sqlite3.connect(spindle_db_path(tmp_path))
    first = conn.execute(
        "SELECT finding_id, turn_id FROM score_findings ORDER BY finding_id"
    ).fetchall()
    conn.close()
    assert run_score(tmp_path) == 0
    conn = sqlite3.connect(spindle_db_path(tmp_path))
    second = conn.execute(
        "SELECT finding_id, turn_id FROM score_findings ORDER BY finding_id"
    ).fetchall()
    count = conn.execute("SELECT COUNT(*) FROM score_findings").fetchone()[0]
    conn.close()
    assert first == second
    assert count == len(first)
    for finding_id, turn_id in first:
        assert finding_id.startswith(turn_id)
        assert finding_id == f"{turn_id}:{finding_id.split(':')[-1]}"


def test_score_idempotent_count(tmp_path: Path) -> None:
    materialize_all(tmp_path)
    run_ingest(tmp_path)
    run_score(tmp_path)
    conn = sqlite3.connect(spindle_db_path(tmp_path))
    n1 = conn.execute("SELECT COUNT(*) FROM score_findings").fetchone()[0]
    conn.close()
    run_score(tmp_path)
    conn = sqlite3.connect(spindle_db_path(tmp_path))
    n2 = conn.execute("SELECT COUNT(*) FROM score_findings").fetchone()[0]
    conn.close()
    assert n1 == n2
    assert n1 > 0


def test_cli_ingest_then_score(tmp_path: Path) -> None:
    materialize_all(tmp_path)
    assert main(["ingest", "--home", str(tmp_path)]) == 0
    assert main(["score", "--home", str(tmp_path)]) == 0


def test_score_missing_db(tmp_path: Path) -> None:
    assert run_score(tmp_path) == 1


def test_profanity_placeholders_only_in_detect() -> None:
    from spindle.score import detect as score_detect

    source = Path(score_detect.__file__).read_text(encoding="utf-8")
    for token in ("damn", "hell", "shit", "fuck"):
        assert token not in source.casefold()
