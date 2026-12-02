import sqlite3

import pytest

from spindle.attribute import attribute
from spindle.cluster import cluster
from spindle.measure import measure
from spindle.propose import propose
from spindle.redact import redact
from spindle.report import render
from spindle.schema import SCHEMA_VERSION, connect
from spindle.score import score
from spindle.segment import segment


def test_schema_connects_in_memory() -> None:
    assert SCHEMA_VERSION == 1
    conn = connect(":memory:")
    assert isinstance(conn, sqlite3.Connection)
    conn.close()


def test_redact_works() -> None:
    assert redact("plain") == "plain"


@pytest.mark.parametrize(
    "call",
    [
        lambda: segment(object()),
        lambda: score(object()),
        lambda: attribute(object()),
        lambda: cluster([]),
        lambda: propose([]),
        lambda: render(object(), format="md"),
        lambda: measure(object()),
    ],
)
def test_pipeline_modules_refuse(call: object) -> None:
    assert callable(call)
    with pytest.raises(NotImplementedError, match="not implemented yet"):
        call()
