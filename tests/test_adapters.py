from pathlib import Path

from spindle.adapters import (
    Adapter,
    AmpAdapter,
    AugmentAdapter,
    ClaudeCodeAdapter,
    CodexAdapter,
    CursorAdapter,
    GrokBuildAdapter,
    IndexBackedAdapter,
    agent_adapters,
)


def test_agent_adapters_satisfy_the_protocol() -> None:
    adapters = agent_adapters()
    assert [item.name for item in adapters] == [
        "claude-code",
        "codex",
        "cursor",
        "grok-build",
        "amp",
        "augment",
    ]
    for item in adapters:
        assert isinstance(item, Adapter)
        roots = item.store_roots(Path("/Users/example"))
        assert roots
        assert all(isinstance(root, Path) for root in roots)


def test_index_backed_adapter_is_not_in_the_doctor_list() -> None:
    assert isinstance(IndexBackedAdapter(), Adapter)
    assert IndexBackedAdapter().store_roots(Path("/Users/example")) == []
    assert "index-backed" not in {item.name for item in agent_adapters()}


def test_explicit_classes_are_distinct() -> None:
    assert ClaudeCodeAdapter.name != CodexAdapter.name
    assert CursorAdapter.name != GrokBuildAdapter.name
    assert AmpAdapter.name == "amp"
    assert AugmentAdapter.name == "augment"
