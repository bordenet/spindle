import sqlite3
from pathlib import Path

import pytest

from spindle.cli import main
from spindle.ingest import spindle_db_path
from spindle.measure.run import run_measure
from spindle.schema import connect
from spindle.score.run import run_score
from spindle.segment.run import run_segment


def _counts(home: Path) -> tuple[int, int, int]:
    conn = sqlite3.connect(spindle_db_path(home))
    sessions = int(conn.execute("SELECT COUNT(*) FROM sessions").fetchone()[0])
    turns = int(conn.execute("SELECT COUNT(*) FROM turns").fetchone()[0])
    findings = int(conn.execute("SELECT COUNT(*) FROM score_findings").fetchone()[0])
    conn.close()
    return sessions, turns, findings


def _seed_scored_home(home: Path) -> None:
    """Three sessions. Score decides corrective; segment yields one task each."""
    db_path = spindle_db_path(home)
    db_path.parent.mkdir(parents=True)
    conn = connect(db_path)
    # One-shot sessions stop after the assistant so a trailing non-corrective
    # human turn does not open a second task under the sealed cut rule.
    one_shot = (
        ("claude-code", "s3", "/Users/example/repo-b", "2026-01-02T12:00:00Z"),
        ("codex", "s1", "/Users/example/repo-a", "2026-01-01T00:00:00Z"),
    )
    for agent, session_id, cwd, updated_at in one_shot:
        conn.execute(
            """
            INSERT INTO sessions (agent, session_id, cwd, source_path, updated_at)
            VALUES (?, ?, ?, ?, ?)
            """,
            (agent, session_id, cwd, f"/synthetic/{session_id}", updated_at),
        )
        conn.execute(
            """
            INSERT INTO turns (agent, session_id, turn_id, seq, role, body)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (agent, session_id, f"{agent}:{session_id}:0", 0, "human", "Please edit the file."),
        )
        conn.execute(
            """
            INSERT INTO turns (agent, session_id, turn_id, seq, role, body)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (agent, session_id, f"{agent}:{session_id}:1", 1, "assistant", "I edited the file."),
        )
    conn.execute(
        """
        INSERT INTO sessions (agent, session_id, cwd, source_path, updated_at)
        VALUES (?, ?, ?, ?, ?)
        """,
        ("codex", "s2", "/Users/example/repo-a", "/synthetic/s2", "2026-01-02T00:00:00Z"),
    )
    for seq, role, body in (
        (0, "human", "Please edit the file."),
        (1, "assistant", "I edited the file."),
        (2, "human", "No. That edit is wrong."),
    ):
        conn.execute(
            """
            INSERT INTO turns (agent, session_id, turn_id, seq, role, body)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            ("codex", "s2", f"codex:s2:{seq}", seq, role, body),
        )
    conn.commit()
    conn.close()
    assert run_score(home) == 0
    assert run_segment(home) == 0


def test_measure_rates_after_segment(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    _seed_scored_home(tmp_path)
    capsys.readouterr()
    before = _counts(tmp_path)
    spindle_files = sorted(p.name for p in (tmp_path / ".spindle").iterdir())

    assert main(["measure", "--home", str(tmp_path)]) == 0
    out = capsys.readouterr().out
    assert out.splitlines() == [
        "one_shot_rate: task = segmented task within a session; "
        "corrective = signal_kind corrective_turn",
        "overall: 2/3 (0.667)",
        "agent: claude-code: 1/1 (1.000)",
        "agent: codex: 1/2 (0.500)",
        "repo: /Users/example/repo-a: 1/2 (0.500)",
        "repo: /Users/example/repo-b: 1/1 (1.000)",
        "day: 2026-01-01: 1/1 (1.000)",
        "day: 2026-01-02: 1/2 (0.500)",
    ]
    assert _counts(tmp_path) == before
    assert sorted(p.name for p in (tmp_path / ".spindle").iterdir()) == spindle_files


def test_measure_since_windows(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    _seed_scored_home(tmp_path)
    assert main(["measure", "--home", str(tmp_path), "--since", "2026-01-02"]) == 0
    out = capsys.readouterr().out
    assert "window: before 2026-01-02" in out
    assert "window: on_or_after 2026-01-02" in out
    before, after = out.split("window: on_or_after 2026-01-02", maxsplit=1)
    assert "overall: 1/1 (1.000)" in before
    assert "overall: 1/2 (0.500)" in after
    assert "day: 2026-01-01: 1/1 (1.000)" in before
    assert "day: 2026-01-02: 1/2 (0.500)" in after
    assert "day: 2026-01-02" not in before.split("window: before 2026-01-02", maxsplit=1)[1]


def test_measure_undated_excluded_from_windows(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    _seed_scored_home(tmp_path)
    conn = sqlite3.connect(spindle_db_path(tmp_path))
    conn.execute(
        """
        INSERT INTO sessions (agent, session_id, cwd, source_path, updated_at)
        VALUES ('codex', 's4', '', '/synthetic/s4', NULL)
        """
    )
    conn.execute(
        """
        INSERT INTO turns (agent, session_id, turn_id, seq, role, body)
        VALUES ('codex', 's4', 'codex:s4:0', 0, 'human', 'Please edit the file.')
        """
    )
    conn.execute(
        """
        INSERT INTO turns (agent, session_id, turn_id, seq, role, body)
        VALUES ('codex', 's4', 'codex:s4:1', 1, 'assistant', 'done')
        """
    )
    conn.commit()
    conn.close()
    assert run_score(tmp_path) == 0
    assert run_segment(tmp_path) == 0

    assert main(["measure", "--home", str(tmp_path), "--since", "2026-01-02"]) == 0
    out = capsys.readouterr().out
    before, rest = out.split("window: on_or_after 2026-01-02", maxsplit=1)
    window_after, undated = rest.split("day: (undated):", maxsplit=1)
    assert "(undated)" not in before
    assert "(unknown)" not in before
    assert "(undated)" not in window_after
    assert undated.strip().startswith("1/1 (1.000)")
    assert "overall: 1/1 (1.000)" in before
    assert "overall: 1/2 (0.500)" in window_after


def test_measure_empty_tasks(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    db_path = spindle_db_path(tmp_path)
    db_path.parent.mkdir(parents=True)
    connect(db_path).close()
    assert main(["measure", "--home", str(tmp_path)]) == 0
    out = capsys.readouterr().out
    assert "overall: n/a (0 tasks)" in out
    assert "1.000" not in out
    assert "0.000" not in out


def test_measure_missing_db(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert run_measure(tmp_path) == 1
    err = capsys.readouterr().err
    assert f"spindle measure: no database at {spindle_db_path(tmp_path)}" in err
    assert "run ingest and score first" in err
    assert "Traceback" not in err


def test_measure_rejects_bad_since(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    db_path = spindle_db_path(tmp_path)
    db_path.parent.mkdir(parents=True)
    connect(db_path).close()
    assert main(["measure", "--home", str(tmp_path), "--since", "yesterday"]) == 1
    err = capsys.readouterr().err
    assert "--since must be YYYY-MM-DD" in err
    assert "Traceback" not in err
