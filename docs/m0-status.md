# Project status

The repository is **public**. M0 through M10 are on `main`. M10 landed under
an operator waiver of the feature-expansion hold.

## Product validation

**Hold further feature expansion** (M10 waived by operator for dual-Mac
runtime). The first offline pilot did not answer whether Spindle saves
reviewer time or whether a proposed instruction prevents a repeat correction.
Operator confirmed `segment` and `measure` on both Macs (2026-12-03). The
Local validation target is locked: `repeated_instruction` on a Codex shipit
session (publisher / safe-chain constraint, six repeats in that session).
Evidence stays in `~/.spindle` and is not committed. Checks 1 and 2 below
are still open.

- A small sample of local Claude Code and Codex sessions yielded no verified
  repeat correction. The timing measured local model inference. Human review
  time remains unmeasured.
- The control passed every synthetic instruction trial, so the trial never
  reproduced the mistake it was meant to prevent.
- A separate exact-match experiment removed a tool-error proposal. Whether it
  removed noise or useful evidence remains unknown.

Resume further feature expansion when both checks pass:

1. Starting with a known repeat correction, independently label comparable
   session sets. A human reviewer using Spindle finds the verified recurrence
   faster while preserving the accuracy of the review.
2. Reproduce the mistake without the instruction on a calibration task. Then
   compare fresh tasks with and without the reviewed instruction under matched
   conditions. The instruction reduces repeat corrections and preserves
   independently verified task completion.

## M10 (segment) — done on `main`

- `spindle segment` writes `tasks` (schema v4); `measure` uses task one-shot rates.
- `spindle run` is ingest → score → segment → propose → report.
- Merged `#40` after CI PASS on `147fc3f` and Local Mac proof (`segment` /
  `measure` on `~`).
- No measured rate from a real home is stored in this repository.
- Operator waived the feature-expansion hold for this milestone only.
- Acceptance packet: `docs/milestones/m10-segment.md`.

## M9 (measure) — done on `main`

- `spindle measure` prints the session one-shot rate from `corrective_turn`
  findings (read-only). One task = one ingested session.
- Merged `#34` after CI PASS on `c4ff8a8` and Local Mac proof.
- No measured rate from a real home is stored in this repository.
- Attribution and clustering stay deferred (task segmentation is M10).
- Acceptance packet: `docs/milestones/m9-measure.md`.

## M8 (show) — done on `main`

- `spindle show <finding_id>` prints one `score_findings` row plus cited turn
  context (read-only).
- Merged `#31` after independent QA PASS on `c31c665` and Local Mac proof.
- Acceptance packet: `docs/milestones/m8-show.md`.

## M7 (Cursor IDE vscdb) — done on `main`

- Native parser for global `state.vscdb` `composerData:` / `bubbleId:` rows,
  alongside CLI agent-transcript JSONL.
- Merged `#28` after independent QA PASS on `4aa30f1` and Local Mac proof
  (21 IDE composer sessions from `state.vscdb`).
- Hosted-only Cursor chats with no local DB rows stay out of scope.
- Acceptance packet: `docs/milestones/m7-cursor-vscdb.md`.

## M6 (Amp legacy ingest) — done on `main`

- Native parser for local Amp thread JSON under `~/.local/share/amp/threads`.
- Hosted ampcode.com threads out of scope.
- Merged `#25` after independent QA PASS; status closeout `#26`.
- Acceptance packet: `docs/milestones/m6-amp-ingest.md`.

## M5 (report) — done on `main`

- `spindle report --home` writes `.spindle/reports/spindle-summary.{md,html}`.
- `spindle run` includes report after propose.
- Merged `#22` after independent QA PASS on `471b9da`.
- Acceptance packet: `docs/milestones/m5-report.md`.

## M4 (run) — done on `main`

- Introduced `spindle run --home` as ingest → score → propose (report added in M5).
- Merged `#19` after independent QA PASS on `e57d5bd`.
- Acceptance packet: `docs/milestones/m4-run.md`.

## M3 (propose) — done on `main`

- `spindle propose --home` writes reviewable `.md` / `.diff` artifacts under
  `<home>/.spindle/proposals/` from `score_findings`.
- Recurrence gate: `--min-evidence` defaults to 2 sessions.
- Idempotent re-propose for unchanged findings.
- `spindle apply` is dry-run only (refuses agent-store writes).

## M2 (score) — done on `main`

- `spindle score --home` labels explicit, behavioral, outcome, and corrective
  evidence on ingested turns into `score_findings`.
- Deterministic checks only; see `docs/signals.md`.
- Idempotent re-score for unchanged sessions.

## M1 (ingest) — done on `main`

- `spindle ingest` reads Claude Code, Codex, Grok Build, and Cursor CLI
  agent-transcripts via native parsers (Amp added in M6).
- SQLite at `<home>/.spindle/spindle.db` with `sessions` and `turns` (roles:
  human, tool, assistant).
- Redaction before persist (stdlib regexes).
- Idempotent re-ingest per session id.
- `spindle doctor` unchanged.

## M0 — done on `main`

- Repository, MIT license, gitignore for session artifacts, gitleaks on
  commit and in CI over full history.
- Package layout, `Adapter` protocol, path stubs, `spindle` CLI.
  `spindle doctor` stats store paths.
- ADR-0001 from actually running deja-vu, cass, and retro-agent on a
  synthetic home. Agent notes in `docs/agents/`. Signal rules in
  `docs/signals.md`. Synthetic fixtures in `tests/fixtures/`.
- Repo topics set: `ai-agents`, `claude-code`, `codex`, `cursor`,
  `memory`, `developer-tools`.

## How it was checked (CoS reconcile, 2026-12-02)

On `main` (`a5e1bad` lineage):

- `uv run ruff check .` → 0
- `uv run ruff format --check .` → 0
- `uv run mypy --strict src` → 0
- `uv run pytest` → 0 (45 passed)
- Synthetic home: `ingest` → `score` → `propose` → 0; Amp safe-skip;
  re-run counts stable; `apply` dry-run refuses writes; `run` stub exits 1

Earlier tool-evaluation excerpts remain in
`docs/adr/evidence/2026-12-02-tool-runs.md`. CI runs the same checks plus
gitleaks over full history.

## Left for later

- Attribution, clustering, launchd (task segmentation is M10).
- Amp hosted-thread export path (M6 ships legacy local JSON only).
- Cursor IDE `state.vscdb` composer bubbles (M7 done on `main`; CLI transcripts
  also ingest).
- Owner Mac live proof: Claude Code, Codex, and Cursor IDE `state.vscdb` via
  `spindle run` on M7 SHA `4aa30f1`.

## Public-readiness checklist

| Item | State |
| --- | --- |
| MIT `LICENSE` (copyright 2026 Matt Bordenet) | Done |
| README claims only what is implemented | Done (M3) |
| Topics | Done |
| Gitleaks clean history; no real transcripts | Done |
| Synthetic fixtures only (`/Users/example`) | Done |
| No swear words in current tree (fixtures use placeholders) | Done |
| GitHub About description matches shipped features | **Needs owner** (API token gets 403) |
| `spindle doctor` on owner's Mac | Done (owner confirmed) |
| Repository visibility | **Public** |

Suggested About text (paste in GitHub Settings → General):

> Offline consolidation for AI coding-agent memory. Ingests local agent
> sessions into SQLite with redaction, scores frustration signals, and emits
> reviewable memory/skill proposals (nothing auto-applied).

## Decisions that need a human

- ADR-0001 picks native adapters and refuses to vendor cass because of the
  OpenAI/Anthropic rider. If the project should shell out to a user-installed
  `cass` or `deja` anyway, that is a change to the ADR.
- Profanity tier weights in `docs/signals.md` are the owner's report, copied
  as design notes. They are not validated.
