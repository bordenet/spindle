"""Render a report artifact from in-memory findings (pipeline stub)."""

from spindle.report.run import report_path, reports_dir, run_report

__all__ = ("report_path", "reports_dir", "run_report", "render")


def render(findings: object, *, format: str) -> str:
    """Future pipeline hook; use ``run_report`` for the CLI."""
    del findings, format
    raise NotImplementedError("not implemented yet")
