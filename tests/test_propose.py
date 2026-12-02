import subprocess
import sys
from pathlib import Path

from spindle.cli import main
from spindle.ingest import run_ingest
from spindle.propose.run import proposals_dir, run_propose
from spindle.score.run import run_score
from synthetic_home import materialize_all, materialize_codex


def _ingest_score(home: Path) -> None:
    materialize_all(home)
    assert run_ingest(home) == 0
    assert run_score(home) == 0


def test_propose_synthetic_home(tmp_path: Path) -> None:
    _ingest_score(tmp_path)
    assert run_propose(tmp_path) == 0
    out = proposals_dir(tmp_path)
    assert out.is_dir()
    md_files = sorted(out.glob("prop-*.md"))
    diff_files = sorted(out.glob("prop-*.diff"))
    assert md_files
    assert len(md_files) == len(diff_files)
    body = md_files[0].read_text(encoding="utf-8")
    assert "Evidence" in body
    assert "Suggested change" in body
    for path in md_files:
        assert "`" in path.read_text(encoding="utf-8")


def test_propose_cites_finding_ids(tmp_path: Path) -> None:
    _ingest_score(tmp_path)
    run_propose(tmp_path)
    bodies = [p.read_text(encoding="utf-8") for p in proposals_dir(tmp_path).glob("prop-*.md")]
    assert bodies
    assert any("turn `" in text for text in bodies)


def test_propose_idempotent(tmp_path: Path) -> None:
    _ingest_score(tmp_path)
    run_propose(tmp_path)
    first = {p.name for p in proposals_dir(tmp_path).glob("prop-*")}
    run_propose(tmp_path)
    second = {p.name for p in proposals_dir(tmp_path).glob("prop-*")}
    assert first == second
    assert first


def test_propose_min_evidence_blocks_sparse(tmp_path: Path) -> None:
    materialize_codex(tmp_path)
    assert run_ingest(tmp_path, agents=["codex"]) == 0
    assert run_score(tmp_path) == 0
    assert run_propose(tmp_path, min_evidence=99) == 0
    assert list(proposals_dir(tmp_path).glob("prop-*.md")) == []


def test_cli_ingest_score_propose(tmp_path: Path) -> None:
    materialize_all(tmp_path)
    assert main(["ingest", "--home", str(tmp_path)]) == 0
    assert main(["score", "--home", str(tmp_path)]) == 0
    assert main(["propose", "--home", str(tmp_path)]) == 0


def test_apply_refuses_agent_stores() -> None:
    result = subprocess.run(
        [sys.executable, "-m", "spindle", "apply", "prop-test"],
        cwd=Path(__file__).resolve().parents[1],
        env={**__import__("os").environ, "PYTHONPATH": "src"},
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 1
    assert "refusing to write agent stores" in result.stderr
