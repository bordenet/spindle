"""Keep tests off any agent store inherited from the process environment."""

import pytest

_AGENT_ENV = (
    "CLAUDE_CONFIG_DIR",
    "CLAUDE_CODE_PROJECT_DIR_NAME",
    "CODEX_HOME",
    "GROK_HOME",
    "CURSOR_CONFIG_DIR",
    "XDG_CONFIG_HOME",
    "XDG_DATA_HOME",
    "XDG_CACHE_HOME",
    "APPDATA",
)


@pytest.fixture(autouse=True)
def _clear_agent_env(monkeypatch: pytest.MonkeyPatch) -> None:
    for key in _AGENT_ENV:
        monkeypatch.delenv(key, raising=False)
