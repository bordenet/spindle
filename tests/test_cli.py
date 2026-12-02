import subprocess
import sys

import pytest

from spindle.cli import main

_STUBS = ("ingest", "score", "report", "propose", "measure", "run")


def test_stub_commands_return_not_implemented(capsys: pytest.CaptureFixture[str]) -> None:
    for command in (*_STUBS, "show", "apply"):
        argv = [command, "synthetic-id"] if command in {"show", "apply"} else [command]
        assert main(argv) == 1
        err = capsys.readouterr().err
        assert "not implemented in M0" in err


def test_ingest_accepts_agent_and_since_then_refuses() -> None:
    assert main(["ingest", "--agent", "claude-code", "--since", "2026-01-01"]) == 1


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


def test_module_entrypoint_matches_the_library() -> None:
    result = subprocess.run(
        [sys.executable, "-m", "spindle", "score"],
        check=False,
        capture_output=True,
        text=True,
    )
    assert result.returncode == 1
    assert "not implemented in M0" in result.stderr
