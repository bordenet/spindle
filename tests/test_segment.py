import sqlite3
from pathlib import Path

from spindle.cli import main
from spindle.ingest import spindle_db_path
from spindle.schema import SCHEMA_VERSION, connect
from spindle.score.run import run_score
from spindle.segment.run import TurnRow, run_segment, segment_turns


def _insert_session(
    conn: sqlite3.Connection,
    *,
    agent: str,
    session_id: str,
    turns: list[tuple[int, str, str]],
) -> None:
    conn.execute(
        """
        INSERT INTO sessions (agent, session_id, cwd, source_path, updated_at)
        VALUES (?, ?, ?, ?, ?)
        """,
        (agent, session_id, "/Users/example/demo", f"/synthetic/{session_id}", "2026-01-01"),
    )
    for seq, role, body in turns:
        conn.execute(
            """
            INSERT INTO turns (agent, session_id, turn_id, seq, role, body)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (agent, session_id, f"{agent}:{session_id}:{seq}", seq, role, body),
        )


def test_segment_two_tasks_for_second_non_corrective_ask(tmp_path: Path) -> None:
    db_path = spindle_db_path(tmp_path)
    db_path.parent.mkdir(parents=True)
    conn = connect(db_path)
    _insert_session(
        conn,
        agent="codex",
        session_id="two-tasks",
        turns=[
            (0, "human", "Please edit the file."),
            (1, "assistant", "I edited the file."),
            (2, "human", "Now update the README."),
            (3, "assistant", "README updated."),
        ],
    )
    conn.commit()
    conn.close()
    assert run_score(tmp_path) == 0
    assert main(["segment", "--home", str(tmp_path)]) == 0

    conn = sqlite3.connect(db_path)
    rows = conn.execute(
        """
        SELECT task_index, start_seq, end_seq
        FROM tasks
        WHERE agent = 'codex' AND session_id = 'two-tasks'
        ORDER BY task_index
        """
    ).fetchall()
    conn.close()
    assert rows == [(0, 0, 1), (1, 2, 3)]


def test_segment_one_task_when_middle_human_is_corrective(tmp_path: Path) -> None:
    db_path = spindle_db_path(tmp_path)
    db_path.parent.mkdir(parents=True)
    conn = connect(db_path)
    _insert_session(
        conn,
        agent="codex",
        session_id="one-task",
        turns=[
            (0, "human", "Please edit the file."),
            (1, "assistant", "I edited the file."),
            (2, "human", "No. That edit is wrong."),
            (3, "assistant", "Fixed."),
        ],
    )
    conn.commit()
    conn.close()
    assert run_score(tmp_path) == 0
    assert run_segment(tmp_path) == 0

    conn = sqlite3.connect(db_path)
    rows = conn.execute(
        """
        SELECT task_index, start_seq, end_seq
        FROM tasks
        WHERE agent = 'codex' AND session_id = 'one-task'
        ORDER BY task_index
        """
    ).fetchall()
    corrective = conn.execute(
        """
        SELECT COUNT(*) FROM score_findings
        WHERE session_id = 'one-task' AND signal_kind = 'corrective_turn'
        """
    ).fetchone()
    conn.close()
    assert corrective is not None and int(corrective[0]) >= 1
    assert rows == [(0, 0, 3)]


def test_segment_idempotent_and_schema_v3(tmp_path: Path) -> None:
    db_path = spindle_db_path(tmp_path)
    db_path.parent.mkdir(parents=True)
    conn = connect(db_path)
    assert SCHEMA_VERSION == 4
    _insert_session(
        conn,
        agent="codex",
        session_id="idem",
        turns=[
            (0, "human", "Please edit the file."),
            (1, "assistant", "Done."),
        ],
    )
    conn.commit()
    conn.close()
    assert run_score(tmp_path) == 0
    assert run_segment(tmp_path) == 0
    conn = sqlite3.connect(db_path)
    task_sql = "SELECT task_id, start_seq, end_seq FROM tasks ORDER BY task_id"
    first = conn.execute(task_sql).fetchall()
    version = conn.execute("SELECT value FROM schema_meta WHERE key = 'version'").fetchone()
    sessions = int(conn.execute("SELECT COUNT(*) FROM sessions").fetchone()[0])
    turns = int(conn.execute("SELECT COUNT(*) FROM turns").fetchone()[0])
    findings = int(conn.execute("SELECT COUNT(*) FROM score_findings").fetchone()[0])
    conn.close()
    assert version == ("4",)
    assert run_segment(tmp_path) == 0
    conn = sqlite3.connect(db_path)
    second = conn.execute(task_sql).fetchall()
    assert second == first
    assert int(conn.execute("SELECT COUNT(*) FROM sessions").fetchone()[0]) == sessions
    assert int(conn.execute("SELECT COUNT(*) FROM turns").fetchone()[0]) == turns
    assert int(conn.execute("SELECT COUNT(*) FROM score_findings").fetchone()[0]) == findings
    conn.close()


def test_segment_missing_db(tmp_path: Path, capsys) -> None:
    assert run_segment(tmp_path) == 1
    err = capsys.readouterr().err
    assert f"spindle segment: no database at {spindle_db_path(tmp_path)}" in err
    assert "Traceback" not in err


def test_segment_turns_unit_cut_rule() -> None:
    turns = [
        TurnRow("t0", 0, "human"),
        TurnRow("t1", 1, "assistant"),
        TurnRow("t2", 2, "human"),
        TurnRow("t3", 3, "assistant"),
    ]
    assert [(s.task_index, s.start_seq, s.end_seq) for s in segment_turns(turns, set())] == [
        (0, 0, 1),
        (1, 2, 3),
    ]
    assert [(s.task_index, s.start_seq, s.end_seq) for s in segment_turns(turns, {"t2"})] == [
        (0, 0, 3)
    ]
