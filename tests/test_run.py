"""Tests for spindle run (ingest → score → segment → propose → report)."""

import subprocess
import sys
from pathlib import Path

import pytest

from spindle.cli import main
from spindle.ingest import spindle_db_path
from spindle.propose.run import proposals_dir
from spindle.report.run import report_path
from spindle.run.run import run_pipeline
from spindle.schema import connect
from synthetic_home import materialize_all, materialize_codex


def _count_sessions(home: Path) -> int:
    conn = connect(spindle_db_path(home))
    try:
        row = conn.execute("SELECT COUNT(*) FROM sessions").fetchone()
        return int(row[0]) if row else 0
    finally:
        conn.close()


def _count_findings(home: Path) -> int:
    conn = connect(spindle_db_path(home))
    try:
        row = conn.execute("SELECT COUNT(*) FROM score_findings").fetchone()
        return int(row[0]) if row else 0
    finally:
        conn.close()


def _count_tasks(home: Path) -> int:
    conn = connect(spindle_db_path(home))
    try:
        row = conn.execute("SELECT COUNT(*) FROM tasks").fetchone()
        return int(row[0]) if row else 0
    finally:
        conn.close()


def test_run_happy_path_synthetic_home(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    materialize_all(tmp_path)
    assert main(["run", "--home", str(tmp_path)]) == 0
    out = capsys.readouterr()
    assert "report is not part of this milestone" not in out.err
    assert spindle_db_path(tmp_path).is_file()
    assert _count_sessions(tmp_path) > 0
    assert _count_findings(tmp_path) > 0
    assert _count_tasks(tmp_path) > 0
    proposals = list(proposals_dir(tmp_path).glob("prop-*.md"))
    assert proposals
    assert report_path(tmp_path, format="md").is_file()


def test_run_short_circuit_on_ingest(tmp_path: Path) -> None:
    assert main(["run", "--home", str(tmp_path), "--agent", "amp"]) == 1
    assert not spindle_db_path(tmp_path).exists() or _count_sessions(tmp_path) == 0


def test_run_short_circuit_on_score_failure(tmp_path: Path, capsys) -> None:
    assert main(["run", "--home", str(tmp_path)]) == 1
    err = capsys.readouterr().err
    assert "run ingest first" in err or "no ingested turns" in err
    assert "report is not part of this milestone" not in err


def test_run_short_circuit_on_propose(tmp_path: Path, monkeypatch) -> None:
    materialize_all(tmp_path)

    def fail_propose(home: Path, *, min_evidence: int = 2, allow_empty: bool = False) -> int:
        del home, min_evidence, allow_empty
        return 3

    monkeypatch.setattr("spindle.run.run.run_propose", fail_propose)
    assert run_pipeline(tmp_path) == 3


def test_run_reports_zero_findings_and_removes_only_stale_proposals(tmp_path: Path) -> None:
    session = tmp_path / ".augment/sessions-v2/synthetic/session.jsonl"
    session.parent.mkdir(parents=True)
    session.write_text(
        '{"type":"session","version":3,"id":"neutral"}\n'
        '{"type":"message","message":{"role":"user",'
        '"content":[{"type":"text","text":"Add a test."}]}}\n',
        encoding="utf-8",
    )
    out = proposals_dir(tmp_path)
    out.mkdir(parents=True)
    stale = out / "prop-tool_error-0123456789ab.md"
    notes = out / "notes.md"
    stale.touch()
    notes.touch()

    assert run_pipeline(tmp_path, agents=["augment"]) == 0
    assert _count_sessions(tmp_path) == 1
    assert "No score findings" in report_path(tmp_path, format="md").read_text(encoding="utf-8")
    assert not stale.exists()
    assert notes.is_file()


def test_run_idempotent(tmp_path: Path) -> None:
    materialize_all(tmp_path)
    assert run_pipeline(tmp_path) == 0
    session_count = _count_sessions(tmp_path)
    finding_count = _count_findings(tmp_path)
    first_props = {p.name for p in proposals_dir(tmp_path).glob("prop-*")}
    assert run_pipeline(tmp_path) == 0
    assert _count_sessions(tmp_path) == session_count
    assert _count_findings(tmp_path) == finding_count
    second_props = {p.name for p in proposals_dir(tmp_path).glob("prop-*")}
    assert first_props == second_props
    assert first_props


def test_run_threads_min_evidence(tmp_path: Path) -> None:
    materialize_codex(tmp_path)
    assert main(["run", "--home", str(tmp_path), "--agent", "codex", "--min-evidence", "99"]) == 0
    assert list(proposals_dir(tmp_path).glob("prop-*.md")) == []


def test_run_amp_and_codex_together(tmp_path: Path, capsys) -> None:
    materialize_all(tmp_path)
    assert main(["run", "--home", str(tmp_path), "--agent", "codex", "--agent", "amp"]) == 0
    captured = capsys.readouterr()
    assert "no parser" not in captured.err
    assert "amp:" in captured.out
    assert report_path(tmp_path, format="md").is_file()


def test_run_cli_entrypoint(tmp_path: Path) -> None:
    materialize_all(tmp_path)
    result = subprocess.run(
        [sys.executable, "-m", "spindle", "run", "--home", str(tmp_path)],
        cwd=Path(__file__).resolve().parents[1],
        env={**__import__("os").environ, "PYTHONPATH": "src"},
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0
    assert "report is not part of this milestone" not in result.stderr
    assert list(proposals_dir(tmp_path).glob("prop-*.md"))
    assert report_path(tmp_path, format="md").is_file()
