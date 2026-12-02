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


def test_schema_is_unopened() -> None:
    assert SCHEMA_VERSION == 0
    with pytest.raises(NotImplementedError, match="not implemented in M0"):
        connect(":memory:")


@pytest.mark.parametrize(
    "call",
    [
        lambda: redact("sk-test"),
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
    with pytest.raises(NotImplementedError, match="not implemented in M0"):
        call()
