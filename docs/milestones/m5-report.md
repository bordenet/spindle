# M5: Report

**Correlation:** `spindle-m5-report`
**Status:** done (merged `#22`, QA PASS on `471b9da`)
**Depends on:** M4 merged on `main`

## Goal

Make `spindle report` write a reviewable summary of the local spindle
database and proposals under `<home>/.spindle/reports/`. Wire `spindle run`
to call report after a successful propose (no more "report skipped" note).
Nothing is written into agent memory or skill stores.

## Acceptance criteria

1. After ingest + score + propose on a synthetic home,
   `uv run spindle report --home <synthetic>` exits 0.
2. A report file is written under `<home>/.spindle/reports/` (markdown by
   default). Optional `--format html` writes an `.html` sibling or instead;
   document the chosen layout in README.
3. The report includes at least: session count, turn count, finding counts
   by `signal_kind`, and proposal ids (or an explicit empty-state section).
   Use only data already in SQLite / proposals; no network; no real user
   quotes from private sessions.
4. Stable output path/name for a given home so re-running `report` overwrites
   rather than accumulating clutter (idempotent).
5. `spindle run --home <synthetic>` exits 0 and runs
   ingest → score → propose → report. On success it must **not** print the
   M4 "report skipped" message. If report returns non-zero, `run` returns
   that code.
6. `doctor`, `ingest`, `score`, `propose`, and `apply` (dry-run refuse) still
   work; `show` and `measure` remain stubs.
7. `uv run ruff check .`, `uv run ruff format --check .`,
   `uv run mypy --strict src`, and `uv run pytest` pass.
8. **README stays current:** "What works today" is M5; command docs describe
   `report` and that `run` includes it; layout table lists report code if
   present. `docs/m0-status.md` and this packet's status are updated only
   after QA PASS + merge (implementer may draft honesty text; CoS marks
   done). Public `docs/cos/` stays free of private-repo references.
9. `docs/agents/amp.md` no longer claims Amp is "M5"; point Amp at **M6**
   (or later) so milestone numbers stay consistent.

## Path claim (implementer)

Allowed: `src/spindle/report/**` (new), `src/spindle/run/**`,
`src/spindle/cli.py`, `tests/**`, `README.md`, `docs/milestones/m5-report.md`,
`docs/m0-status.md`, `docs/cos/operating.md` project section (queue state),
`docs/agents/amp.md` (M5→M6 renumber only).

Forbidden: Amp parser implementation; `show`/`measure` bodies; agent-store
writes; network; swear words; private repo links; launchd plists.

## Evidence to return

- Branch, HEAD SHA, PR URL
- Report path layout
- Gate exit codes
- Confirmation README reflects M5 before handoff
