import sqlite3

import pytest

from spindle.attribute import attribute
from spindle.cluster import cluster
from spindle.propose import propose
from spindle.redact import redact
from spindle.report import render
from spindle.schema import SCHEMA_VERSION, connect
from spindle.score import score


def test_schema_connects_in_memory() -> None:
    assert SCHEMA_VERSION == 4
    conn = connect(":memory:")
    assert isinstance(conn, sqlite3.Connection)
    tables = {
        row[0]
        for row in conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()
    }
    assert {"tasks", "tool_outcomes", "score_findings"}.issubset(tables)
    conn.close()


def test_redact_works() -> None:
    assert redact("plain") == "plain"


@pytest.mark.parametrize(
    "call",
    [
        lambda: score(object()),
        lambda: attribute(object()),
        lambda: cluster([]),
        lambda: propose([]),
        lambda: render(object(), format="md"),
    ],
)
def test_pipeline_modules_refuse(call: object) -> None:
    assert callable(call)
    with pytest.raises(NotImplementedError, match="not implemented yet"):
        call()
