# M0 status

Scaffold only. M1 (ingest) has not been started.

## Done

- Repository, MIT license, gitignore for session artifacts, gitleaks on
  commit and in CI over full history.
- Package layout, `Adapter` protocol, path stubs, `spindle` CLI.
  `spindle doctor` stats store paths. Every other command exits 1 with
  `not implemented in M0`.
- ADR-0001 from actually running deja-vu, cass, and retro-agent on a
  synthetic home. Agent notes in `docs/agents/`. Signal rules in
  `docs/signals.md`. Synthetic fixtures in `tests/fixtures/`.
- Repo topics set: `ai-agents`, `claude-code`, `codex`, `cursor`,
  `memory`, `developer-tools`.

## How it was checked

`uv run ruff check`, `uv run ruff format --check`, `uv run mypy --strict src`,
and `uv run pytest` on this branch. Tool-evaluation commands and output
excerpts are in `docs/adr/evidence/2026-12-02-tool-runs.md`. Those tools were
not pointed at `/home/ubuntu`. CI on the M0 PR ran the same checks plus
gitleaks over full history.

## Left for later milestones

- Parsers, SQLite migrations, redaction, segmentation, scoring, attribution,
  clustering, proposals, reports, measurement, launchd.
- Grok Build's on-disk memory directory was not in the docs that were
  fetched. Amp's current local transcript path is not in Amp's threads
  page. Cursor skill directories were not confirmed in Cursor's docs.
- No path in `docs/agents/` has been checked on the owner's Mac with
  `spindle doctor`.

## Public-readiness checklist

| Item | State |
| --- | --- |
| MIT `LICENSE` (copyright 2026 Matt Bordenet) | Done |
| README claims only what M0 implements | Done (this PR) |
| Topics | Done |
| Gitleaks clean history; no real transcripts | Done |
| Synthetic fixtures only (`/Users/example`) | Done |
| No swear words in current tree (fixtures use placeholders) | Done |
| GitHub About description matches M0 | **Needs owner** (API token gets 403) |
| `spindle doctor` on owner's Mac | Done (owner confirmed) |
| Flip visibility to public | Pending |

Suggested About text (paste in GitHub Settings → General):

> Offline consolidation for AI coding-agent memory. M0 is a scaffold: doctor
> checks local agent store paths; ingestion, scoring, and proposals are not
> implemented yet.

## Decisions that need a human

- ADR-0001 picks native adapters and refuses to vendor cass because of the
  OpenAI/Anthropic rider. If the project should shell out to a user-installed
  `cass` or `deja` anyway, that is a change to the ADR.
- Profanity tier weights in `docs/signals.md` are the owner's report, copied
  as design notes. They are not validated.
- When to make the repository public (after the About text is fixed).
