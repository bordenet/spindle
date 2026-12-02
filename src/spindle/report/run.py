"""Summarize the spindle database and proposals as a local report file."""

from __future__ import annotations

import html
import sqlite3
import sys
from collections.abc import Mapping
from pathlib import Path

from spindle.ingest import spindle_db_path
from spindle.propose.run import proposals_dir
from spindle.schema import connect

_REPORT_BASENAME = "spindle-summary"


def reports_dir(home: Path) -> Path:
    return home / ".spindle" / "reports"


def report_path(home: Path, *, format: str) -> Path:
    ext = "html" if format == "html" else "md"
    return reports_dir(home) / f"{_REPORT_BASENAME}.{ext}"


def _proposal_ids(home: Path) -> list[str]:
    prop_root = proposals_dir(home)
    if not prop_root.is_dir():
        return []
    ids = sorted(p.stem for p in prop_root.glob("prop-*.md"))
    return ids


def _load_stats(conn: sqlite3.Connection) -> tuple[int, int, Mapping[str, int]]:
    sessions = conn.execute("SELECT COUNT(*) FROM sessions").fetchone()
    turns = conn.execute("SELECT COUNT(*) FROM turns").fetchone()
    session_count = int(sessions[0]) if sessions else 0
    turn_count = int(turns[0]) if turns else 0
    rows = conn.execute(
        """
        SELECT signal_kind, COUNT(*) AS n
        FROM score_findings
        GROUP BY signal_kind
        ORDER BY signal_kind
        """
    ).fetchall()
    by_kind = {str(row[0]): int(row[1]) for row in rows}
    return session_count, turn_count, by_kind


def _render_markdown(
    *,
    session_count: int,
    turn_count: int,
    by_kind: Mapping[str, int],
    proposal_ids: list[str],
) -> str:
    lines = [
        "# Spindle summary",
        "",
        "## Database",
        f"- Sessions: {session_count}",
        f"- Turns: {turn_count}",
        "",
        "## Findings by signal_kind",
    ]
    if by_kind:
        for kind, count in sorted(by_kind.items()):
            lines.append(f"- `{kind}`: {count}")
    else:
        lines.append("_No score findings._")
    lines.extend(["", "## Proposals"])
    if proposal_ids:
        for pid in proposal_ids:
            lines.append(f"- `{pid}`")
    else:
        lines.append("_No proposal artifacts (run propose or check min-evidence)._")
    lines.append("")
    return "\n".join(lines)


def _render_html(
    *,
    session_count: int,
    turn_count: int,
    by_kind: Mapping[str, int],
    proposal_ids: list[str],
) -> str:
    kind_rows = "".join(
        f"<li><code>{html.escape(kind)}</code>: {count}</li>"
        for kind, count in sorted(by_kind.items())
    )
    if not kind_rows:
        kind_rows = "<li><em>No score findings.</em></li>"
    if proposal_ids:
        prop_rows = "".join(f"<li><code>{html.escape(pid)}</code></li>" for pid in proposal_ids)
    else:
        prop_rows = "<li><em>No proposal artifacts.</em></li>"
    return (
        "<!DOCTYPE html>\n"
        '<html lang="en">\n'
        "<head>\n"
        '  <meta charset="utf-8" />\n'
        "  <title>Spindle summary</title>\n"
        "</head>\n"
        "<body>\n"
        "  <h1>Spindle summary</h1>\n"
        "  <h2>Database</h2>\n"
        "  <ul>\n"
        f"    <li>Sessions: {session_count}</li>\n"
        f"    <li>Turns: {turn_count}</li>\n"
        "  </ul>\n"
        "  <h2>Findings by signal_kind</h2>\n"
        f"  <ul>\n    {kind_rows}\n  </ul>\n"
        "  <h2>Proposals</h2>\n"
        f"  <ul>\n    {prop_rows}\n  </ul>\n"
        "</body>\n"
        "</html>\n"
    )


def run_report(home: Path, *, format: str = "md") -> int:
    """Write or overwrite the summary report under *home*."""
    if format not in ("md", "html"):
        print(f"spindle report: unknown format {format!r}", file=sys.stderr)
        return 2

    db_path = spindle_db_path(home)
    if not db_path.is_file():
        print(
            f"spindle report: no database at {db_path} (run ingest and score first)",
            file=sys.stderr,
        )
        return 1

    conn = connect(db_path)
    try:
        session_count, turn_count, by_kind = _load_stats(conn)
    finally:
        conn.close()

    proposal_ids = _proposal_ids(home)
    body = (
        _render_html(
            session_count=session_count,
            turn_count=turn_count,
            by_kind=by_kind,
            proposal_ids=proposal_ids,
        )
        if format == "html"
        else _render_markdown(
            session_count=session_count,
            turn_count=turn_count,
            by_kind=by_kind,
            proposal_ids=proposal_ids,
        )
    )

    out_path = report_path(home, format=format)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(body, encoding="utf-8")

    print(f"spindle report: wrote {out_path}", file=sys.stdout)
    return 0
