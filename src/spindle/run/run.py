"""Chain ingest, score, and propose for one home directory."""

from __future__ import annotations

import sys
from pathlib import Path

from spindle.ingest import run_ingest
from spindle.propose.run import run_propose
from spindle.score.run import run_score

_REPORT_SKIPPED = "spindle run: report is not part of this milestone (skipped; not implemented)"


def run_pipeline(
    home: Path,
    *,
    agents: list[str] | None = None,
    since: str | None = None,
    min_evidence: int = 2,
) -> int:
    """Run ingest, then score, then propose. Stop on the first non-zero exit."""
    code = run_ingest(home, agents=agents, since=since)
    if code != 0:
        return code

    code = run_score(home)
    if code != 0:
        return code

    code = run_propose(home, min_evidence=min_evidence)
    if code != 0:
        return code

    print(_REPORT_SKIPPED, file=sys.stderr)
    return 0
