"""Propose reviewable diffs. Never writes agent memory files in place."""

from spindle.propose.run import proposals_dir, run_propose

__all__ = ["proposals_dir", "run_propose", "propose"]


def propose(clusters: object) -> list[object]:
    """Future task-level API; CLI uses ``run_propose`` today."""
    del clusters
    raise NotImplementedError("not implemented yet")
