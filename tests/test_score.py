import json
import sqlite3
from pathlib import Path

from spindle.cli import main
from spindle.ingest import run_ingest, spindle_db_path
from spindle.schema import SCHEMA_VERSION, connect
from spindle.score.run import run_score
from synthetic_home import materialize_all, materialize_codex


def test_schema_includes_findings_outcomes_and_tasks(tmp_path: Path) -> None:
    conn = connect(tmp_path / "t.db")
    assert SCHEMA_VERSION == 4
    tables = {
        row[0]
        for row in conn.execute("SELECT name FROM sqlite_master WHERE type = 'table'").fetchall()
    }
    assert {"score_findings", "tool_outcomes", "tasks"}.issubset(tables)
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
    assert int(version[0]) == SCHEMA_VERSION
    assert (
        conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name='score_findings'"
        ).fetchone()
        is not None
    )
    assert (
        conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name='tool_outcomes'"
        ).fetchone()
        is not None
    )
    assert (
        conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name='tasks'"
        ).fetchone()
        is not None
    )
    conn.close()


def _score_auggie(home: Path, messages: list[dict[str, object]]) -> set[tuple[int, str]]:
    path = home / ".augment" / "sessions-v2" / "demo" / "synthetic.jsonl"
    path.parent.mkdir(parents=True)
    rows = [{"type": "session", "id": "synthetic", "version": 3}]
    rows.extend({"type": "message", "message": message} for message in messages)
    path.write_text("\n".join(json.dumps(row) for row in rows) + "\n", encoding="utf-8")
    assert run_ingest(home, agents=["augment"]) == 0
    assert run_score(home) == 0
    conn = sqlite3.connect(spindle_db_path(home))
    try:
        return set(
            conn.execute("SELECT seq, signal_kind FROM score_findings JOIN turns USING(turn_id)")
        )
    finally:
        conn.close()


def _message(role: str, text: str, **fields: object) -> dict[str, object]:
    return {"role": role, "content": [{"type": "text", "text": text}], **fields}


def test_tool_errors_use_recorded_outcomes_not_output_words(tmp_path: Path) -> None:
    findings = _score_auggie(
        tmp_path,
        [
            _message("user", "Read the log."),
            _message("toolResult", "error: documentation example", toolName="view", isError=False),
            _message("toolResult", "Another error: example without metadata", toolName="view"),
            _message("toolResult", "Could not read the file", toolName="view", isError=True),
            {"role": "bashExecution", "exitCode": 7, "output": "Stopped unexpectedly"},
            {"role": "bashExecution", "exitCode": 0, "output": "error: log entry"},
        ],
    )
    assert findings == {(3, "tool_error"), (4, "tool_error")}


def test_polling_requires_same_pending_job_not_same_output(tmp_path: Path) -> None:
    def poll(terminal: int, status: str) -> dict[str, object]:
        return _message(
            "toolResult",
            f"Here is the output from terminal {terminal} (status: {status}):\n",
            toolName="read-process",
            isError=False,
        )

    findings = _score_auggie(
        tmp_path,
        [
            _message("user", "Wait for the build."),
            *[_message("toolResult", "Saved successfully.", toolName="edit", isError=False)] * 3,
            poll(1, "running"),
            poll(2, "running"),
            poll(1, "running"),
            poll(1, "running"),
            poll(2, "completed"),
            poll(2, "running"),
            poll(2, "running"),
        ],
    )
    assert findings == {(7, "polling_loop")}


def test_feedback_and_repetition_use_context_across_turns(tmp_path: Path) -> None:
    findings = _score_auggie(
        tmp_path,
        [
            _message("user", "Please keep the table spacing."),
            _message("assistant", "I adjusted the page."),
            _message("user", "OF COURSE—YES"),
            _message("user", "Much worse. You rolled back to a previous regression."),
            _message("user", "Keep the table spacing!"),
            _message("user", "Keep the table spacing!"),
            _message("assistant", "Should I run the checks?"),
            _message("user", "1. YES. 2. YES. 3. YES."),
            _message("user", "Review the transcript.\n\n```\nNo. Stop. No. Stop.\n```"),
            _message("user", "Use pytest. Use pytest."),
            _message("user", "No, thanks."),
            _message("user", "Stop here. I'll do this myself."),
        ],
    )
    assert {seq for seq, kind in findings if kind == "corrective_turn"} == {3, 4, 11}
    assert {seq for seq, kind in findings if kind == "repeated_instruction"} == {4}
    assert {seq for seq, kind in findings if kind == "abandoned"} == {11}


def test_v2_migration_keeps_turns_and_does_not_guess_old_outcomes(tmp_path: Path) -> None:
    _score_auggie(
        tmp_path,
        [
            _message("user", "Build it."),
            _message("toolResult", "The build failed", toolName="bash", isError=True),
        ],
    )
    with sqlite3.connect(spindle_db_path(tmp_path)) as conn:
        conn.execute("DROP TABLE tool_outcomes")
        conn.execute("UPDATE schema_meta SET value='2' WHERE key='version'")
    upgraded = connect(spindle_db_path(tmp_path))
    assert upgraded.execute("SELECT COUNT(*) FROM score_findings").fetchone()[0] == 1
    assert upgraded.execute("SELECT COUNT(*) FROM turns").fetchone()[0] == 2
    upgraded.close()

    assert run_score(tmp_path) == 0
    with sqlite3.connect(spindle_db_path(tmp_path)) as conn:
        assert conn.execute("SELECT COUNT(*) FROM score_findings").fetchone()[0] == 0
    assert run_ingest(tmp_path, agents=["augment"]) == 0
    assert run_score(tmp_path) == 0
    with sqlite3.connect(spindle_db_path(tmp_path)) as conn:
        assert conn.execute("SELECT status, name FROM tool_outcomes").fetchone() == (
            "failure",
            "bash",
        )
        assert conn.execute("SELECT COUNT(*) FROM score_findings").fetchone()[0] == 1


def test_feedback_survives_pasted_output_and_new_tasks_reset_context(tmp_path: Path) -> None:
    findings = _score_auggie(
        tmp_path,
        [
            _message("user", "Keep ./config."),
            _message("assistant", "I'll leave it alone."),
            _message("user", "Keep /config."),
            _message("assistant", "I adjusted the setup."),
            _message("user", "Output:\n```text\nNo.\n```\nStill broken. Keep `/config`."),
            _message("user", "New task. Revert the experiment."),
            _message("assistant", "Done."),
            _message(
                "user", "Example:\n```text\nA marker ``` inside code.\nStill broken.\n```\nThanks."
            ),
        ],
    )
    assert {seq for seq, kind in findings if kind == "corrective_turn"} == {4}
    assert {seq for seq, kind in findings if kind == "repeated_instruction"} == {4}


def test_metadata_only_subagent_outcomes_are_scored(tmp_path: Path) -> None:
    messages = [_message("user", "Check the review worker.")]
    messages.extend(
        {
            "role": "toolResult",
            "content": [],
            "toolName": "get-subagent-result",
            "isError": False,
            "details": {"status": status, "agentId": "synthetic-agent"},
        }
        for status in ("running", "running", "running", "failed")
    )
    assert _score_auggie(tmp_path, messages) == {(3, "polling_loop"), (4, "tool_error")}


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
