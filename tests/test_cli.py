import subprocess
import sys
from pathlib import Path

import pytest

from spindle.cli import main

_STUBS = ("report", "propose", "measure", "run", "show", "apply")


def test_stub_commands_return_not_implemented(capsys: pytest.CaptureFixture[str]) -> None:
    for command in _STUBS:
        argv = [command, "synthetic-id"] if command in {"show", "apply"} else [command]
        assert main(argv) == 1
        err = capsys.readouterr().err
        assert "not implemented yet" in err


def test_ingest_accepts_agent_and_since(tmp_path: Path) -> None:
    from synthetic_home import materialize_codex

    materialize_codex(tmp_path)
    argv = ["ingest", "--home", str(tmp_path), "--agent", "codex", "--since", "2026-01-01"]
    assert main(argv) == 0


def test_unknown_agent_is_rejected() -> None:
    with pytest.raises(SystemExit) as raised:
        main(["ingest", "--agent", "not-an-agent"])
    assert raised.value.code != 0


def test_show_requires_an_id() -> None:
    with pytest.raises(SystemExit) as raised:
        main(["show"])
    assert raised.value.code != 0


def test_report_rejects_unknown_format() -> None:
    with pytest.raises(SystemExit) as raised:
        main(["report", "--format", "pdf"])
    assert raised.value.code != 0


def test_module_entrypoint_matches_the_library(tmp_path: Path) -> None:
    result = subprocess.run(
        [sys.executable, "-m", "spindle", "score", "--home", str(tmp_path)],
        check=False,
        capture_output=True,
        text=True,
        env={**__import__("os").environ, "PYTHONPATH": "src"},
        cwd=Path(__file__).resolve().parents[1],
    )
    assert result.returncode == 1
    assert "run ingest first" in result.stderr
