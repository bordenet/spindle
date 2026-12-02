# M9: `spindle measure`

**Correlation:** `spindle-m9-measure`
**Status:** done (merged `#34`, CI PASS + Local Mac proof on `c4ff8a8`)
**Depends on:** M8 merged on `main`

## Goal

Make `spindle measure` print the one-shot rate from an existing spindle
database. Read-only against `<home>/.spindle/spindle.db`. No agent-store
writes. Do not segment tasks, cluster, or attribute. Do not add `measure`
to `spindle run`.

## Sealed definitions

- **Task** for this milestone is one ingested session (`sessions.agent`,
  `sessions.session_id`). Finer segmentation stays unbuilt.
- **Not one-shot** means that session has at least one `score_findings` row
  with `signal_kind = 'corrective_turn'`. Measure must not rescan turn text
  and must not invent a second corrective predicate.
- **Rate** for a group is `one_shot/sessions` plus a three-decimal fraction,
  e.g. `2/3 (0.667)`. Zero sessions print `n/a (0 sessions)`, never `1.000`
  or `0.000`.
- **Repo** is `sessions.cwd`. NULL or blank cwd prints as `(unknown)`.
- **Day** is the `YYYY-MM-DD` prefix of `sessions.updated_at`. NULL, blank,
  or a value that does not start with `YYYY-MM-DD` prints as `(undated)`.
- **`--since YYYY-MM-DD`** compares two windows. `before` is dated sessions
  strictly before that date. `on_or_after` is dated sessions on or after it.
  Undated sessions stay out of both windows and still appear as
  `day: (undated)`.

Stdout labels (stable, one fact per line, groups sorted):

```text
overall: 2/3 (0.667)
agent: <agent>: 1/2 (0.500)
repo: <cwd-or-(unknown)>: 1/1 (1.000)
day: <YYYY-MM-DD-or-(undated)>: 0/1 (0.000)
```

Sort `agent` and `repo` lines ascending by label. Sort `day` lines by date,
with `(undated)` last. With `--since`, print a `window: before <date>` block
and a `window: on_or_after <date>` block, each with `overall`, `agent`,
`repo`, and `day` lines for that window only. A first line is required:

```text
one_shot_rate: session = one ingested session; corrective = signal_kind corrective_turn
```

## Acceptance criteria

1. After `score` on a database that contains sessions, `uv run spindle measure --home <home>` exits 0 and prints the header plus `overall`, `agent`, `repo`, and `day` lines to stdout. No file is written under `.spindle/` by this command.
2. A test that runs `score` (not hand-inserted `corrective_turn` rows) produces a known mix of sessions with and without `corrective_turn`. The test may set `sessions.cwd` and `sessions.updated_at` after scoring. `measure` stdout matches the sealed rate strings for overall, each agent, each repo, and each day, including `2/3 (0.667)` if that fraction occurs.
3. The same home with `--since` equal to one of those dates prints both `window: before …` and `window: on_or_after …`, and the window totals match the dated sessions only.
4. A home with a database and zero sessions exits 0 and prints `overall: n/a (0 sessions)`. It does not print a fake 100% rate.
5. Missing database exits 1 with a clear stderr message (no traceback), same shape as show: `spindle measure: no database at <path> (run ingest and score first)`.
6. `--since` that is not `YYYY-MM-DD` exits non-zero with a clear message (no traceback).
7. Re-running `measure` does not change `sessions`, `turns`, or `score_findings` row counts. `doctor`, `ingest`, `score`, `propose`, `report`, `run`, `show`, and `apply` (dry-run refuse) still work. `run` does not call `measure`.
8. `uv run ruff check .`, `uv run ruff format --check .`, `uv run mypy --strict src`, and `uv run pytest` pass. `measure` is no longer a stub (`not implemented yet` / `NotImplementedError`).
9. **README stays current:** "What works today (M9)"; document `measure`, the session task unit, and that the number is a count of sessions with zero `corrective_turn` findings. "Not built yet" still lists task segmentation, attribution, and clustering. No measured rate from a real home is committed. Update `docs/m0-status.md` / this packet status to **done** only after QA PASS + Local Mac proof (or operator waiver) + merge. Implementer may draft honesty text; CoS marks done.
10. Public `docs/cos/` stays free of private-repo references.

## Path claim (implementer)

Allowed: `src/spindle/measure/**`, `src/spindle/cli.py`, `tests/**`,
`README.md`, `docs/milestones/m9-measure.md`, `docs/m0-status.md`,
`docs/cos/operating.md` project section (queue state only).

Forbidden: task segmentation, clustering, attribution; changing score
predicates; calling `measure` from `run`; agent-store writes; network;
swear words; private repo links; committing real-home measure output.

## Publish rule

Cloud implementation may open the PR. Squash-merge of the implementation
onto `main` waits for independent QA PASS **and** Local Mac real-home
results (command exits 0 on `~`, stdout has `overall:` and does not contain
turn body text). Docs-only packet merge does not need that proof.

## Evidence to return

- Branch, HEAD SHA
- Sample `measure` stdout on the synthetic acceptance home (synthetic paths only)
- Gate exit codes
- Confirmation README is M9-accurate and states the session task unit
