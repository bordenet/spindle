# M10: Task segmentation

**Correlation:** `spindle-m10-segment`
**Status:** done (merged `#40`, CI PASS + Local Mac proof on `147fc3f`)
**Depends on:** M9 merged on `main`

## Goal

Split each ingested session into tasks, persist them, and make
`spindle measure` report the one-shot rate over **tasks** (not sessions).
Read-only against agent stores. No attribution, clustering, or agent-store
writes. Do not add `measure` to `spindle run`.

## Decision record (sealed)

Debate chose **clean break** over dual-mode measure and segment-only deferral:
the north star is a task one-shot rate; keeping a session default would paper
over the milestone. Soft human continuations without a `corrective_turn`
label stay in the same task (accepted limitation).

## Sealed definitions

- **Task** is a contiguous turn range inside one session
  (`agent`, `session_id`, `task_index` starting at 0).
- **Cut rule:** task 0 begins at the first turn of the session. A new task
  begins at a `human` turn that (a) has **no** `score_findings` row with
  `signal_kind = 'corrective_turn'` for that `turn_id`, and (b) is preceded,
  since the current task start, by at least one `assistant` or `tool` turn.
  Corrective human turns stay inside the open task.
- **Empty `corrective_turn` set** (score never labeled any, or score not yet
  useful): the cut rule still runs; every qualifying non-corrective human
  turn after agent activity starts a new task.
- **One-shot task:** zero `corrective_turn` findings whose `turn_id` falls
  inside that task's turn range (inclusive). Measure must not invent a
  second corrective predicate.
- **Rate** for a group is `one_shot/tasks` plus a three-decimal fraction,
  e.g. `2/3 (0.667)`. Zero tasks print `n/a (0 tasks)`, never a fake
  `1.000` / `0.000`.
- **Repo** remains `sessions.cwd` (inherited by every task in the session).
  NULL or blank → `(unknown)`.
- **Day** remains the `YYYY-MM-DD` prefix of `sessions.updated_at`.
  Bad/missing → `(undated)`.
- **`--since YYYY-MM-DD`** keeps the M9 window shape (`before` /
  `on_or_after`); undated sessions' tasks stay out of both windows and still
  appear as `day: (undated)`.

Stdout header (stable):

```text
one_shot_rate: task = segmented task within a session; corrective = signal_kind corrective_turn
```

Group lines keep M9 labels (`overall`, `agent`, `repo`, `day`) but counts
are **tasks**. Sort rules unchanged from M9.

## Acceptance criteria

1. After ingest + score on a synthetic home,
   `uv run spindle segment --home <home>` exits 0, creates/updates a `tasks`
   table (schema version 4; v3 already shipped `tool_outcomes`), and is
   idempotent for unchanged sessions (re-segment replaces that session's
   tasks; row set stable).
2. A fixture session with: human ask → assistant → human ask (non-corrective)
   → assistant yields **two** tasks. The same shape with a middle human turn
   that score labels `corrective_turn` yields **one** task.
3. `uv run spindle measure --home <home>` after segment exits 0, prints the
   task header plus `overall` / `agent` / `repo` / `day` lines using **task**
   counts (`n/a (0 tasks)` when empty). Session-unit rates are gone (no
   bridge flag).
4. `--since` window behavior matches the sealed definitions; invalid
   `--since` exits non-zero with a clear message (no traceback).
5. Missing database: `segment` and `measure` exit 1 with clear stderr (no
   traceback), same family as show/measure today.
6. Re-running `segment` / `measure` does not change `sessions`, `turns`, or
   `score_findings` counts. `doctor`, `ingest`, `score`, `propose`, `report`,
   `show`, and `apply` (dry-run refuse) still work.
7. `spindle run` becomes ingest → score → **segment** → propose → report.
   `run` still does not call `measure`.
8. `uv run ruff check .`, `uv run ruff format --check .`,
   `uv run mypy --strict src`, and `uv run pytest` pass. `segment` is no
   longer a stub (`NotImplementedError` / `not implemented yet` for the CLI
   path). Legacy `spindle.segment.segment(session)` may remain a thin wrapper
   or be replaced — tests must not require the old raise for the shipped CLI.
9. **README stays current:** "What works today (M10)"; document `segment`,
   task-unit `measure`, and the cut rule at a glance. "Not built yet" still
   lists attribution and clustering (not task segmentation). No measured
   rate from a real home is committed. Update `docs/m0-status.md` / this
   packet status to **done** only after QA PASS + Local Mac proof (or
   operator waiver) + merge. Implementer may draft honesty text; CoS marks
   done.
10. Public `docs/cos/` stays free of private-repo references.

## Path claim (implementer)

Allowed: `src/spindle/segment/**`, `src/spindle/measure/**`,
`src/spindle/schema/**`, `src/spindle/run/**`, `src/spindle/cli.py`,
`tests/**`, `README.md`, `docs/milestones/m10-segment.md`,
`docs/m0-status.md`, `docs/cos/operating.md` project section (queue state
only).

Forbidden: attribution, clustering; changing score predicates; calling
`measure` from `run`; agent-store writes; network; swear words; private
repo links; committing real-home measure/segment output; dual-mode
session/task measure flags.

## Publish rule

Cloud or local implementation may open the PR. Squash-merge of the
implementation onto `main` waits for independent QA PASS **and** Local Mac
real-home results in the CoS session (`segment` and `measure` exit 0 on `~`;
`measure` stdout has task-header + `overall:`; no turn body text committed).
Docs-only packet merge does not need that proof.

## Evidence to return

- Branch, HEAD SHA
- Synthetic segment task counts for the two sealed fixture shapes
- Sample `measure` stdout on the synthetic home (synthetic paths only)
- Gate exit codes
- Confirmation README is M10-accurate and states the task unit + cut rule
