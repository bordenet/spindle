# M2: Score

**Correlation:** `spindle-m2-score`
**Status:** done (merged `#10`, QA PASS; CoS merged scrubbed `docs/cos`)
**Depends on:** M1 merged on `main` (`38f9010` or later)

## Goal

Make `spindle score` read ingested turns from `<home>/.spindle/spindle.db`,
apply the evidence rules in `docs/signals.md`, and persist score rows that
later milestones can cite. No proposals yet. No network.

## Acceptance criteria

1. `uv run spindle ingest --home <synthetic>` then `uv run spindle score --home <synthetic>`
   exits 0 (add `--home` to score if missing).
2. Scores are stored in SQLite (new table(s) or documented columns) with a
   stable id, session key, and enough detail to cite turn id / signal class.
3. Human-turn explicit signals are detected without spelling real swear words
   in source: map fixture placeholders `[hard-profanity]`, `[mid-profanity]`,
   `[weak-profanity]` plus corrections / ALL-CAPS / repeated instructions as
   documented in `docs/signals.md` and fixtures.
4. Tool-error / non-zero exit evidence can be recorded as behavioral
   evidence, but is not labeled as "user frustration" by itself.
5. A first cut of **corrective turn** labeling exists (human turn that rejects
   or redirects the prior attempt). Document the heuristic; it need not be
   perfect.
6. Re-running `score` is idempotent for unchanged sessions.
7. `doctor` and `ingest` still work; `propose` / `report` / `run` remain stubs.
8. `ruff`, `mypy --strict src`, and `pytest` pass. README "What works today"
   reflects M2 honestly. Update `docs/milestones/m1-ingest.md` status to done
   if not already.

## Path claim (implementer)

Allowed: `src/spindle/score/**`, `src/spindle/segment/**` if needed for
corrective/task cuts, `src/spindle/schema/**`, `src/spindle/cli.py`,
`src/spindle/types.py`, `tests/**`, `README.md`, `docs/milestones/**`,
`docs/signals.md` only for clarifying non-secret wording.

Forbidden: proposals that write memory files, vendoring cass/deja, network,
spelling real swear words in-tree, Amp inventing a parser.

## Evidence to return

- Branch, HEAD SHA, PR URL
- Schema additions
- Signal classes implemented
- Test command results
