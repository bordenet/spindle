from pathlib import Path

import pytest

from spindle.adapters import AugmentAdapter, CursorAdapter
from spindle.cli import main


def test_doctor_is_read_only_and_reports_each_root(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    projects = tmp_path / ".claude" / "projects"
    projects.mkdir(parents=True)
    (projects / "note.txt").write_text("synthetic\n", encoding="utf-8")
    before = sorted(p.relative_to(tmp_path).as_posix() for p in tmp_path.rglob("*"))

    assert main(["doctor", "--home", str(tmp_path)]) == 0
    out = capsys.readouterr().out
    after = sorted(p.relative_to(tmp_path).as_posix() for p in tmp_path.rglob("*"))
    assert before == after

    assert f"home\t{tmp_path}" in out
    assert f"claude-code\tfound\t{projects}" in out
    assert f"codex\tmissing\t{tmp_path / '.codex' / 'sessions'}" in out
    assert f"codex\tmissing\t{tmp_path / '.codex' / 'archived_sessions'}" in out
    assert f"codex\tmissing\t{tmp_path / '.codex' / 'session_index.jsonl'}" in out
    vscdb = CursorAdapter().store_roots(tmp_path)[0]
    assert f"cursor\tmissing\t{vscdb}" in out
    assert f"cursor\tmissing\t{tmp_path / '.cursor' / 'projects'}" in out
    assert f"grok-build\tmissing\t{tmp_path / '.grok' / 'sessions'}" in out
    assert f"grok-build\tmissing\t{tmp_path / '.grok' / 'grok.db'}" in out
    assert f"amp\tmissing\t{tmp_path / '.local' / 'share' / 'amp' / 'threads'}" in out
    for root in AugmentAdapter().store_roots(tmp_path):
        assert f"augment\tmissing\t{root}" in out
    assert "index-backed is not used (ADR-0001)" in out
    assert ".spindle" not in out


def test_doctor_honors_codex_home(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    custom = tmp_path / "custom-codex"
    (custom / "sessions").mkdir(parents=True)
    monkeypatch.setenv("CODEX_HOME", str(custom))
    assert main(["doctor", "--home", str(tmp_path)]) == 0
    out = capsys.readouterr().out
    assert f"codex\tfound\t{custom / 'sessions'}" in out
    assert f"codex\tmissing\t{tmp_path / '.codex' / 'sessions'}" not in out
