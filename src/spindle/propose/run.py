"""Read score findings and write reviewable proposal artifacts."""

from __future__ import annotations

import hashlib
import re
import sqlite3
import sys
from dataclasses import dataclass
from pathlib import Path

from spindle.ingest import spindle_db_path
from spindle.schema import connect

_PROPOSAL_FILE = re.compile(r"prop-[\w-]*-[0-9a-f]{12}\.(?:md|diff)")


@dataclass(frozen=True, slots=True)
class FindingRow:
    finding_id: str
    agent: str
    session_id: str
    turn_id: str
    signal_class: str
    signal_kind: str
    category: str
    excerpt: str


@dataclass(frozen=True, slots=True)
class ProposalGroup:
    signal_kind: str
    signal_class: str
    findings: tuple[FindingRow, ...]

    @property
    def session_keys(self) -> frozenset[tuple[str, str]]:
        return frozenset((f.agent, f.session_id) for f in self.findings)


def proposals_dir(home: Path) -> Path:
    return home / ".spindle" / "proposals"


def _proposal_id(signal_kind: str, finding_ids: tuple[str, ...]) -> str:
    payload = f"{signal_kind}\n" + "\n".join(sorted(finding_ids))
    digest = hashlib.sha256(payload.encode("utf-8")).hexdigest()[:12]
    safe_kind = "".join(c if c.isalnum() or c in "-_" else "-" for c in signal_kind)
    return f"prop-{safe_kind}-{digest}"


def _load_findings(conn: sqlite3.Connection) -> list[FindingRow]:
    rows = conn.execute(
        """
        SELECT
            finding_id, agent, session_id, turn_id,
            signal_class, signal_kind, category, excerpt
        FROM score_findings
        ORDER BY signal_kind, finding_id
        """
    ).fetchall()
    return [
        FindingRow(
            finding_id=str(r[0]),
            agent=str(r[1]),
            session_id=str(r[2]),
            turn_id=str(r[3]),
            signal_class=str(r[4]),
            signal_kind=str(r[5]),
            category=str(r[6]),
            excerpt=str(r[7]),
        )
        for r in rows
    ]


def _group_findings(findings: list[FindingRow]) -> list[ProposalGroup]:
    by_kind: dict[str, list[FindingRow]] = {}
    for row in findings:
        by_kind.setdefault(row.signal_kind, []).append(row)
    groups: list[ProposalGroup] = []
    for kind in sorted(by_kind):
        rows = sorted(by_kind[kind], key=lambda f: f.finding_id)
        groups.append(
            ProposalGroup(
                signal_kind=kind,
                signal_class=rows[0].signal_class,
                findings=tuple(rows),
            )
        )
    return groups


def _passes_gate(group: ProposalGroup, min_evidence: int) -> bool:
    if min_evidence < 1:
        return False
    sessions = group.session_keys
    count = len(group.findings)
    return len(sessions) >= min_evidence and count >= min_evidence


_SUGGESTION_TARGET: dict[str, tuple[str, str]] = {
    "tool_error": (
        "rule",
        "Use the recorded outcome to diagnose a tool failure. "
        "Change the input or tool before retrying a permanent error.",
    ),
    "polling_loop": (
        "rule",
        "Avoid repeated wait/poll loops; use bounded retries with explicit stop conditions.",
    ),
    "corrective_turn": (
        "memory",
        "When the user sends a corrective turn, stop and re-read the last instruction.",
    ),
    "profanity_hard": (
        "memory",
        "Strong frustration often means the same mistake happened again—verify before editing.",
    ),
    "profanity_mid": (
        "memory",
        "Mid-tier frustration often flags the wrong file or approach.",
    ),
    "profanity_weak": (
        "skill",
        "Weak annoyance cues: try an alternate approach before escalating.",
    ),
    "correction": (
        "rule",
        "Identify what the user corrected and verify that behavior before claiming completion.",
    ),
    "all_caps": (
        "rule",
        "Extract the concrete instruction or correction and preserve its scope.",
    ),
    "repeated_instruction": (
        "rule",
        "When an instruction is restated after an attempt, check the prior result against it.",
    ),
    "outcome_abandon": ("memory", "Task abandonment signals the approach failed—change strategy."),
}


def _default_suggestion(signal_kind: str, signal_class: str) -> tuple[str, str]:
    mapped = _SUGGESTION_TARGET.get(signal_kind)
    if mapped is not None:
        return mapped
    if signal_kind.startswith("profanity"):
        return ("memory", f"Address recurring {signal_class} frustration before the next attempt.")
    return ("rule", f"Reduce recurring {signal_kind.replace('_', ' ')} friction in future tasks.")


def _render_markdown(proposal_id: str, group: ProposalGroup) -> str:
    target, body = _default_suggestion(group.signal_kind, group.signal_class)
    lines = [
        f"# Proposal `{proposal_id}`",
        "",
        "## Summary",
        f"- Signal kind: `{group.signal_kind}`",
        f"- Signal class: `{group.signal_class}`",
        f"- Suggested target: **{target}**",
        f"- Sessions cited: {len(group.session_keys)}",
        f"- Findings cited: {len(group.findings)}",
        "",
        "## Evidence",
    ]
    for f in group.findings:
        lines.append(
            f"- `{f.finding_id}` ({f.agent}/{f.session_id}, turn `{f.turn_id}`): {f.excerpt}"
        )
    lines.extend(
        [
            "",
            "## Suggested change",
            "",
            body,
            "",
            "_Review only. Spindle does not write agent stores automatically._",
            "",
        ]
    )
    return "\n".join(lines)


def _render_diff(proposal_id: str, group: ProposalGroup) -> str:
    target, body = _default_suggestion(group.signal_kind, group.signal_class)
    fake_path = {
        "rule": ".cursor/rules/spindle-suggested-rule.mdc",
        "memory": ".spindle/suggested-memory.md",
        "skill": ".cursor/skills/spindle-suggested/SKILL.md",
    }.get(target, ".spindle/suggested-change.md")
    text = body if body.endswith("\n") else body + "\n"
    lines = [
        f"--- a/{fake_path}",
        f"+++ b/{fake_path}",
        "@@ -0,0 +1,3 @@",
        f"+# spindle proposal {proposal_id}",
        f"+# signal: {group.signal_kind}",
    ]
    for part in text.strip().split("\n"):
        lines.append(f"+{part}")
    lines.append("")
    return "\n".join(lines)


def _write_group(out_dir: Path, group: ProposalGroup) -> str:
    finding_ids = tuple(f.finding_id for f in group.findings)
    proposal_id = _proposal_id(group.signal_kind, finding_ids)
    md_path = out_dir / f"{proposal_id}.md"
    diff_path = out_dir / f"{proposal_id}.diff"
    md_path.write_text(_render_markdown(proposal_id, group), encoding="utf-8")
    diff_path.write_text(_render_diff(proposal_id, group), encoding="utf-8")
    return proposal_id


def run_propose(home: Path, *, min_evidence: int = 2, allow_empty: bool = False) -> int:
    """Emit proposal artifacts for recurring score findings under *home*."""
    db_path = spindle_db_path(home)
    if not db_path.is_file():
        print(
            f"spindle propose: no database at {db_path} (run ingest and score first)",
            file=sys.stderr,
        )
        return 1

    conn = connect(db_path)
    findings = _load_findings(conn)
    conn.close()
    if not findings and not allow_empty:
        print("spindle propose: no score findings (run score first)", file=sys.stderr)
        return 1

    out_dir = proposals_dir(home)
    out_dir.mkdir(parents=True, exist_ok=True)

    groups = _group_findings(findings)
    eligible = [g for g in groups if _passes_gate(g, min_evidence)]
    written: list[str] = []
    for group in eligible:
        written.append(_write_group(out_dir, group))

    keep = {f"{pid}.md" for pid in written} | {f"{pid}.diff" for pid in written}
    for path in out_dir.iterdir():
        if _PROPOSAL_FILE.fullmatch(path.name) and path.name not in keep and path.is_file():
            path.unlink()

    print(
        f"spindle propose: {len(written)} proposal(s) under {out_dir} "
        f"(min-evidence={min_evidence})",
        file=sys.stdout,
    )
    return 0
