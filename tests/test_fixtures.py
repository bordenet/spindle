import json
from pathlib import Path

_FIXTURES = Path(__file__).resolve().parent / "fixtures"
_AGENTS = ("claude-code", "codex", "cursor", "grok-build", "amp", "augment")
_SIGNALS = (
    "explicit_correction",
    "explicit_profanity_hard",
    "explicit_profanity_mid",
    "explicit_profanity_weak",
    "explicit_all_caps",
    "explicit_repeated",
    "behavioral_tool_error",
    "behavioral_polling_loop",
    "outcome_not_achieved",
)


def test_synthetic_fixtures_cover_each_agent_and_signal() -> None:
    for agent in _AGENTS:
        path = _FIXTURES / f"{agent}.json"
        body = path.read_text(encoding="utf-8")
        assert "@" not in body
        payload = json.loads(body)
        assert payload["synthetic"] is True
        assert payload["agent"] == agent
        assert payload["cwd"].startswith("/Users/example")
        ids = [item["id"] for item in payload["signals"]]
        assert ids == list(_SIGNALS)
        for item in payload["signals"]:
            assert item["speaker"] in {"human", "tool"}


def test_real_fixture_directories_are_gitignored() -> None:
    gitignore = (
        Path(__file__).resolve().parents[1].joinpath(".gitignore").read_text(encoding="utf-8")
    )
    for pattern in (
        "*.jsonl",
        "*.vscdb",
        ".spindle/",
        "**/.spindle/",
        "fixtures/real/",
        "tests/fixtures/real/",
    ):
        assert pattern in gitignore
    assert not (_FIXTURES / "real").exists()
    assert list(_FIXTURES.rglob("*.jsonl")) == []
    assert list(_FIXTURES.rglob("*.vscdb")) == []
