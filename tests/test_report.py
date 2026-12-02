"""Tests for spindle report."""

import subprocess
import sys
from pathlib import Path

import pytest

from spindle.cli import main
from spindle.ingest import run_ingest
from spindle.propose.run import run_propose
from spindle.report.run import report_path, reports_dir, run_report
from spindle.run.run import run_pipeline
from spindle.score.run import run_score
from synthetic_home import materialize_all


def _ingest_score_propose(home: Path) -> None:
    materialize_all(home)
    assert run_ingest(home) == 0
    assert run_score(home) == 0
    assert run_propose(home) == 0


def test_report_synthetic_home_md(tmp_path: Path) -> None:
    _ingest_score_propose(tmp_path)
    assert run_report(tmp_path, format="md") == 0
    path = report_path(tmp_path, format="md")
    assert path.is_file()
    body = path.read_text(encoding="utf-8")
    assert "## Database" in body
    assert "Sessions:" in body
    assert "Turns:" in body
    assert "## Findings by signal_kind" in body
    assert "## Proposals" in body
    assert "prop-" in body


def test_report_html_format(tmp_path: Path) -> None:
    _ingest_score_propose(tmp_path)
    assert run_report(tmp_path, format="html") == 0
    path = report_path(tmp_path, format="html")
    assert path.suffix == ".html"
    body = path.read_text(encoding="utf-8")
    assert "<h1>Spindle summary</h1>" in body
    assert "Sessions:" in body


def test_report_idempotent(tmp_path: Path) -> None:
    _ingest_score_propose(tmp_path)
    run_report(tmp_path)
    first_mtime = report_path(tmp_path, format="md").stat().st_mtime_ns
    first_body = report_path(tmp_path, format="md").read_text(encoding="utf-8")
    run_report(tmp_path)
    path = report_path(tmp_path, format="md")
    assert path.stat().st_mtime_ns >= first_mtime
    assert path.read_text(encoding="utf-8") == first_body
    assert list(reports_dir(tmp_path).glob("spindle-summary.*")) == [path]


def test_report_no_database(tmp_path: Path) -> None:
    assert run_report(tmp_path) == 1


def test_report_empty_proposals_section(tmp_path: Path) -> None:
    materialize_all(tmp_path)
    assert run_ingest(tmp_path) == 0
    assert run_score(tmp_path) == 0
    assert run_propose(tmp_path, min_evidence=99) == 0
    assert run_report(tmp_path) == 0
    body = report_path(tmp_path, format="md").read_text(encoding="utf-8")
    assert "No proposal artifacts" in body


def test_cli_report_home(tmp_path: Path) -> None:
    _ingest_score_propose(tmp_path)
    assert main(["report", "--home", str(tmp_path)]) == 0


def test_run_includes_report(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    materialize_all(tmp_path)
    assert run_pipeline(tmp_path) == 0
    err = capsys.readouterr().err
    assert "report is not part of this milestone" not in err
    assert report_path(tmp_path, format="md").is_file()


def test_run_short_circuit_skips_report(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    materialize_all(tmp_path)
    assert run_ingest(tmp_path) == 0
    assert run_score(tmp_path) == 0

    def fail_report(home: Path, *, format: str = "md") -> int:
        del home, format
        return 4

    monkeypatch.setattr("spindle.run.run.run_report", fail_report)

    def ok_propose(home: Path, *, min_evidence: int = 2) -> int:
        return run_propose(home, min_evidence=min_evidence)

    monkeypatch.setattr("spindle.run.run.run_propose", ok_propose)
    assert run_pipeline(tmp_path) == 4
    assert not report_path(tmp_path, format="md").exists()


def test_report_cli_module(tmp_path: Path) -> None:
    _ingest_score_propose(tmp_path)
    result = subprocess.run(
        [sys.executable, "-m", "spindle", "report", "--home", str(tmp_path), "--format", "html"],
        cwd=Path(__file__).resolve().parents[1],
        env={**__import__("os").environ, "PYTHONPATH": "src"},
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0
    assert report_path(tmp_path, format="html").is_file()
