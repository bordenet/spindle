"""Chain ingest, score, segment, propose, and report for one home directory."""

from __future__ import annotations

from pathlib import Path

from spindle.ingest import run_ingest
from spindle.propose.run import run_propose
from spindle.report.run import run_report
from spindle.score.run import run_score
from spindle.segment.run import run_segment


def run_pipeline(
    home: Path,
    *,
    agents: list[str] | None = None,
    since: str | None = None,
    min_evidence: int = 2,
) -> int:
    """Run ingest → score → segment → propose → report. Stop on first failure."""
    code = run_ingest(home, agents=agents, since=since)
    if code != 0:
        return code

    code = run_score(home)
    if code != 0:
        return code

    code = run_segment(home)
    if code != 0:
        return code

    code = run_propose(home, min_evidence=min_evidence, allow_empty=True)
    if code != 0:
        return code

    return run_report(home, format="md")
