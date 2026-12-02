# Project status

The repository is **public**. M0 shipped the scaffold; M1 adds ingestion.

## M1 (ingest) — done on branch `cursor/m1-ingest-3e8b`

- `spindle ingest` reads Claude Code, Codex, Grok Build, and Cursor CLI
  agent-transcripts via native parsers; Amp reports a safe skip message.
- SQLite at `<home>/.spindle/spindle.db` with `sessions` and `turns` (roles:
  human, tool, assistant).
- Redaction before persist (stdlib regexes).
- Idempotent re-ingest per session id.
- `spindle doctor` unchanged; other pipeline commands remain stubbed.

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

## How it was checked

`uv run ruff check`, `uv run ruff format --check`, `uv run mypy --strict src`,
and `uv run pytest` on the M1 branch. Tool-evaluation commands and output
excerpts are in `docs/adr/evidence/2026-12-02-tool-runs.md`. Those tools were
not pointed at `/home/ubuntu`. CI runs the same checks plus gitleaks over full
history.

## M2 (score) — in review

- `spindle score --home` labels explicit, behavioral, outcome, and corrective
  evidence on ingested turns into `score_findings`.
- Deterministic checks only; see `docs/signals.md`.

## Left for later milestones

- Task segmentation, attribution, clustering, proposals, reports, measurement,
  launchd.
- Amp local thread parser (format not stabilized in docs).
- Cursor IDE `state.vscdb` composer bubbles (CLI transcripts ingest today).
- No path in `docs/agents/` has been checked on the owner's Mac with live
  transcripts beyond `spindle doctor`.

## Public-readiness checklist

| Item | State |
| --- | --- |
| MIT `LICENSE` (copyright 2026 Matt Bordenet) | Done |
| README claims only what is implemented | Done (M1 ingest) |
| Topics | Done |
| Gitleaks clean history; no real transcripts | Done |
| Synthetic fixtures only (`/Users/example`) | Done |
| No swear words in current tree (fixtures use placeholders) | Done |
| GitHub About description matches shipped features | **Needs owner** (API token gets 403) |
| `spindle doctor` on owner's Mac | Done (owner confirmed) |
| Repository visibility | **Public** |

Suggested About text (paste in GitHub Settings → General):

> Offline consolidation for AI coding-agent memory. M1 ingests local agent
> sessions into SQLite with redaction; scoring and proposals are not
> implemented yet.

## Decisions that need a human

- ADR-0001 picks native adapters and refuses to vendor cass because of the
  OpenAI/Anthropic rider. If the project should shell out to a user-installed
  `cass` or `deja` anyway, that is a change to the ADR.
- Profanity tier weights in `docs/signals.md` are the owner's report, copied
  as design notes. They are not validated.