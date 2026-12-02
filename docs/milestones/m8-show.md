# M8: `spindle show`

**Correlation:** `spindle-m8-show`
**Status:** done (merged `#31`, QA PASS + Local Mac proof on `c31c665`)
**Depends on:** M7 merged on `main`

## Goal

Make `spindle show <finding_id>` print one `score_findings` row plus enough
local context (session ids, the cited turn, optional neighboring turns) so a
human can inspect a finding from report/propose output. Read-only against
`<home>/.spindle/spindle.db`. No agent-store writes. `measure` stays a stub.

## Acceptance criteria

1. After ingest + score on a synthetic home, pick a real `finding_id` from
   SQLite. `uv run spindle show <finding_id> --home <synthetic>` exits 0 and
   prints to stdout (not a required file under `.spindle/`).
2. Output includes at least: `finding_id`, `signal_kind` / category, `agent`,
   `session_id`, `turn_id`, `weight`, and the stored `excerpt`. Prefer also
   printing the cited turn's role and a short body (from `turns`), truncated
   if long.
3. Unknown `finding_id` exits non-zero with a clear message (no traceback).
4. `--home` works the same way as other commands (default: user home).
5. `doctor`, `ingest`, `score`, `propose`, `report`, `run`, and `apply`
   (dry-run refuse) still work; `measure` remains stub (`not implemented yet`).
6. `uv run ruff check .`, `uv run ruff format --check .`,
   `uv run mypy --strict src`, and `uv run pytest` pass.
7. **README stays current:** "What works today (M8)"; document `show`;
   `measure` still listed as not built. Update `docs/m0-status.md` / this
   packet status only after QA PASS + merge (implementer may draft honesty
   text; CoS marks done).
8. Public `docs/cos/` stays free of private-repo references. Mark done only
   after QA PASS + Local Mac proof (or operator waiver) + merge.

## Path claim (implementer)

Allowed: `src/spindle/show/**` (new), `src/spindle/cli.py`, `tests/**`,
`README.md`, `docs/milestones/m8-show.md`, `docs/m0-status.md`,
`docs/cos/operating.md` project section (queue state).

Forbidden: implementing `measure` / segment / cluster / attribute bodies;
agent-store writes; network; swear words; private repo links; changing
score/propose semantics.

## Evidence to return

- Branch, HEAD SHA
- Sample `show` stdout on a synthetic finding id (redacted / synthetic only)
- Gate exit codes
- Confirmation README is M8-accurate
