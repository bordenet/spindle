# spindle

Offline consolidation for AI coding-agent memory.

Spindle reads local session transcripts after the fact, looks for signs a
task did not succeed on the first try, and (in later milestones) proposes
reviewable changes to memories, rules, and skills. It is named for sleep
spindles: bursts of brain activity during sleep linked to consolidating the
day's experiences, preferentially the emotionally significant ones.
Frustration in a session is the signal that something is worth learning from.

The idea follows Lamis Mukta, "Learning While You Sleep: Beyond Memory to
Dreaming", AI Native DevCon London 2026
(<https://x.com/AmitSha77280075/status/2127273922739773636>). Mukta's point
that matters here: an agent writing memory inside a session cannot see the
pattern across sessions, so a separate pass has to review transcripts and
propose memory changes a person accepts or rejects. She put it this way:
"when you get frustrated that your agent keeps making the same mistake over
sessions, it just doesn't understand how frustrating that is, because it has
a new context window in each of those."

This repository is milestone M0: a scaffold. Ingestion, scoring, proposals,
and measurement are not implemented. Commands that are not implemented exit
non-zero and print `not implemented in M0`.

## One-shot rate

The north star, once measurement exists, is the one-shot rate: the share of
tasks completed with zero corrective user turns. A corrective turn is a later
human turn that tells the agent the previous attempt was wrong, incomplete,
or off-target. The rate is reported per agent, per repo, over time. Spindle
does not compute it yet. No number in this repository is a measured one-shot
rate.

## Quickstart

Requires Python 3.12+ and [uv](https://docs.astral.sh/uv/).

```sh
uv sync --group dev
uv run spindle doctor
uv run spindle ingest    # exits 1: not implemented in M0
```

`spindle doctor` checks whether the usual Claude Code, Codex, Cursor, Grok
Build, and Amp store paths exist. It does not read session files and it does
not create `~/.spindle`. Pass `--home` to point it at another home directory.

`spindle run` is the command a nightly job would call (ingest, then score,
then propose, then report). It is not implemented. No launchd plist is
installed or shipped.

## Privacy

- Agent stores are read-only. Spindle does not write into `~/.claude`,
  `~/.codex`, Cursor's `state.vscdb`, `~/.grok`, or Amp's thread directory.
- No network calls in the Python package. No telemetry, no account, no cloud
  service.
- Redaction of secrets before any analysis is part of the design and is not
  implemented yet. There will be no switch that turns it off silently.
- Proposals, when they exist, are diffs a person applies. Nothing is written
  into a memory file in place.
- Do not commit transcripts. `.gitignore` blocks `*.jsonl`, `*.vscdb`,
  `.spindle/`, and `fixtures/real/`. CI runs gitleaks over the full git
  history. Fixtures in this repo are synthetic, with paths under
  `/Users/example`.

## Layout

| Path | What it is in M0 |
| --- | --- |
| `src/spindle/adapters/` | `Adapter` protocol and per-agent path stubs |
| `src/spindle/cli.py` | The commands above |
| `docs/adr/0001-ingestion-strategy.md` | Why ingestion is native adapters |
| `docs/agents/` | Where each agent stores sessions, memory, and skills |
| `docs/signals.md` | How frustration evidence is allowed to be counted |
| `docs/m0-status.md` | What this milestone did and did not do |

## License

MIT. Copyright 2026 Matt Bordenet.
