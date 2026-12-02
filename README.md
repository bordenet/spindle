# spindle

Offline consolidation for AI coding-agent memory.

Named for sleep spindles: bursts of brain activity during sleep linked to
consolidating the day's experiences, preferentially the emotionally
significant ones. Frustration in a session is the signal that something is
worth learning from.

## Status

**Milestone M0 (scaffold).** Shipped and tested today:

- A Python package and `spindle` CLI
- `spindle doctor`: read-only check of whether local agent store paths exist
- Docs for agent store layouts, signal rules, and the ingestion ADR
- CI: ruff, mypy `--strict` on `src`, pytest, gitleaks over full history

**Not implemented.** Ingestion, redaction, task segmentation, frustration
scoring, attribution, proposals, reports, and one-shot measurement. Those
commands exit non-zero and print `not implemented in M0`.

Nothing in this repository claims to read your sessions or change your
memory files yet.

## Direction

After M0, spindle will review local transcripts from Claude Code, Codex,
Cursor, and Grok Build (Amp later), look for tasks that did not succeed on
the first try, and propose reviewable diffs to memories, rules, and skills.
A person accepts or rejects those proposals. Nothing is written in place.

The idea follows Lamis Mukta, "Learning While You Sleep: Beyond Memory to
Dreaming", AI Native DevCon London 2026
(<https://x.com/AmitSha77280075/status/2127273922739773636>). An agent that
only writes memory inside a session cannot see patterns across sessions, so
a separate offline pass has to review transcripts and propose changes. As
Mukta put it: "when you get frustrated that your agent keeps making the same
mistake over sessions, it just doesn't understand how frustrating that is,
because it has a new context window in each of those."

### One-shot rate

The north star, once measurement exists, is the **one-shot rate**: the share
of tasks completed with zero corrective user turns. A corrective turn is a
later human turn that tells the agent the previous attempt was wrong,
incomplete, or off-target. The rate is reported per agent, per repo, over
time. Spindle does not compute it yet. No number in this repository is a
measured one-shot rate.

### Non-goals (v0)

- No runtime memory server, MCP server, or in-session hooks
- No cloud service, account, or telemetry
- No auto-applying changes to memory or skill files
- No vendor-only feature that cannot work across supported agents

## Quickstart

Requires Python 3.12+ and [uv](https://docs.astral.sh/uv/).

```sh
git clone https://github.com/bordenet/spindle.git
cd spindle
uv sync --group dev
uv run spindle doctor
uv run spindle ingest    # exits 1: not implemented in M0
```

`spindle doctor` checks whether the usual Claude Code, Codex, Cursor, Grok
Build, and Amp store paths exist under your home directory. It does not open
session files and it does not create `~/.spindle`. Pass `--home` to point it
at another home directory (useful for tests).

`spindle run` is the command a nightly job would call later (ingest, score,
propose, report). It is not implemented. No launchd plist is installed or
shipped.

## Privacy

- Agent stores are read-only by design. Spindle must not write into
  `~/.claude`, `~/.codex`, Cursor's `state.vscdb`, `~/.grok`, or Amp's
  thread directory.
- The Python package makes no network calls. No telemetry, no account, no
  cloud service.
- Redaction of secrets before any analysis is part of the design and is not
  implemented yet. There will be no switch that turns it off silently.
- Proposals, when they exist, are diffs a person applies. Nothing is written
  into a memory file in place.
- Do not commit transcripts. `.gitignore` blocks `*.jsonl`, `*.vscdb`,
  `.spindle/`, and `fixtures/real/`. CI runs gitleaks over the full git
  history. Fixtures in this repo are synthetic only, with paths under
  `/Users/example`.

## Layout

| Path | What it is in M0 |
| --- | --- |
| `src/spindle/adapters/` | `Adapter` protocol and per-agent path stubs |
| `src/spindle/cli.py` | CLI entry points |
| `docs/adr/0001-ingestion-strategy.md` | Why ingestion is native adapters |
| `docs/agents/` | Session, memory, and skill paths per agent |
| `docs/signals.md` | How frustration evidence is allowed to be counted |
| `docs/m0-status.md` | Milestone checklist |

## Development

```sh
uv sync --group dev
uv run ruff check .
uv run ruff format --check .
uv run mypy --strict src
uv run pytest
```

## License

MIT. Copyright 2026 Matt Bordenet. See [LICENSE](LICENSE).
