# M3: Propose

**Correlation:** `spindle-m3-propose`
**Status:** done (pending QA on `cursor/m3-propose-3e8b`)
**Depends on:** M2 merged on `main`

## Goal

Make `spindle propose` read score findings from
`<home>/.spindle/spindle.db` and emit **reviewable proposal artifacts**
(markdown and/or unified diffs) that a person can accept or reject. Never
write into agent memory, rules, or skill files automatically.

## Acceptance criteria

1. After `ingest` + `score` on a synthetic home, `uv run spindle propose --home <synthetic>`
   exits 0 (add `--home` if missing).
2. Proposals are written under `<home>/.spindle/proposals/` (or documented
   equivalent), one file per proposal, with a stable id.
3. Each proposal cites at least one `finding_id` / turn evidence from
   `score_findings` and states a concrete suggested change (memory, rule, or
   skill text). Fake/synthetic wording is fine; do not invent real user quotes
   from private sessions.
4. Recurring-pattern gate: only propose when evidence meets the
   `docs/signals.md` bar (at least two episodes / two root sessions) **or**
   document a documented M3-dev exception with `--min-evidence` defaulting to 2.
5. Re-running `propose` is idempotent for unchanged findings (same proposal
   ids, no duplicate clutter).
6. `apply` remains a stub or a dry-run that refuses to write agent stores.
7. `doctor`, `ingest`, and `score` still work; `run` may orchestrate
   ingest→score→propose or stay stubbed with a clear message.
8. `ruff`, `mypy --strict src`, `pytest` pass. README reflects M3 honestly.
   Mark `docs/milestones/m2-score.md` status done. Public `docs/cos/` must
   stay free of private-repo references.

## Path claim (implementer)

Allowed: `src/spindle/propose/**`, `src/spindle/attribute/**` and
`src/spindle/cluster/**` if needed for grouping, `src/spindle/cli.py`,
`src/spindle/schema/**`, `src/spindle/types.py`, `tests/**`, `README.md`,
`docs/milestones/**`, `docs/signals.md` for clarifying non-secret wording.

Forbidden: writing into `~/.claude`, `~/.codex`, Cursor stores, etc.;
network; vendoring cass/deja; spelling real swear words; linking private
repos from this public tree.

## Evidence to return

- Branch, HEAD SHA, PR URL
- Proposal file layout
- How recurrence / `--min-evidence` works
- Test results
