# Project status

The repository is **public**. M0 through M4 are on `main`. M5 (report) is in
flight on feature branches until QA PASS and merge.

## M5 (report) — in flight

- `spindle report --home` writes `<home>/.spindle/reports/spindle-summary.md`
  (or `.html` with `--format html`).
- `spindle run` chains report after propose; no skip note.
- Acceptance packet: `docs/milestones/m5-report.md`.

## M4 (run) — done on `main`

- `spindle run --home` orchestrated ingest → score → propose; `report` was
  skipped with an explicit note (pre-M5 on `main`).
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
  agent-transcripts via native parsers; Amp reports a safe skip message.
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

- Task segmentation refinements, attribution, clustering polish, reports,
  measurement, launchd / `spindle run`.
- Amp local thread parser (format not stabilized in docs).
- Cursor IDE `state.vscdb` composer bubbles (CLI transcripts ingest today).
- No path in `docs/agents/` has been checked on the owner's Mac with live
  transcripts beyond `spindle doctor`.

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
