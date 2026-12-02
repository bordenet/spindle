import sqlite3
import subprocess
import sys
from pathlib import Path

import pytest

from spindle.cli import main
from spindle.ingest import spindle_db_path
from spindle.show.run import run_show
from synthetic_home import materialize_codex


def test_show_finding_stdout(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    materialize_codex(tmp_path)
    assert main(["ingest", "--home", str(tmp_path)]) == 0
    assert main(["score", "--home", str(tmp_path)]) == 0

    conn = sqlite3.connect(spindle_db_path(tmp_path))
    finding_id = conn.execute(
        "SELECT finding_id FROM score_findings ORDER BY finding_id LIMIT 1"
    ).fetchone()
    conn.close()
    assert finding_id is not None

    assert main(["show", finding_id[0], "--home", str(tmp_path)]) == 0
    out = capsys.readouterr().out
    assert f"finding_id: {finding_id[0]}" in out
    assert "signal_kind:" in out
    assert "category:" in out
    assert "agent:" in out
    assert "session_id:" in out
    assert "turn_id:" in out
    assert "weight:" in out
    assert "excerpt:" in out
    assert "cited_turn:" in out
    assert "role:" in out
    assert "body:" in out


def test_show_unknown_finding(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    materialize_codex(tmp_path)
    assert main(["ingest", "--home", str(tmp_path)]) == 0
    assert main(["score", "--home", str(tmp_path)]) == 0
    assert main(["show", "no-such-finding", "--home", str(tmp_path)]) == 1
    err = capsys.readouterr().err
    assert "unknown finding_id" in err
    assert "no-such-finding" in err


def test_show_missing_db(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert run_show(tmp_path, "any-id") == 1
    err = capsys.readouterr().err
    assert "no database" in err


def test_show_module_entrypoint(tmp_path: Path) -> None:
    materialize_codex(tmp_path)
    assert main(["ingest", "--home", str(tmp_path)]) == 0
    assert main(["score", "--home", str(tmp_path)]) == 0

    conn = sqlite3.connect(spindle_db_path(tmp_path))
    fid = conn.execute("SELECT finding_id FROM score_findings LIMIT 1").fetchone()
    conn.close()
    assert fid is not None
    result = subprocess.run(
        [sys.executable, "-m", "spindle", "show", fid[0], "--home", str(tmp_path)],
        check=False,
        capture_output=True,
        text=True,
        env={**__import__("os").environ, "PYTHONPATH": "src"},
        cwd=Path(__file__).resolve().parents[1],
    )
    assert result.returncode == 0
    assert "finding_id:" in result.stdout
