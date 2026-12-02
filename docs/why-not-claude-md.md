# Why not just `CLAUDE.md`?

People already put guardrails in `CLAUDE.md`, `AGENTS.md`, and skills. That
works until the file grows, gets split into skills, and the skill pile still
cannot see what went wrong *across* sessions and *across* products.

## The usual ladder

1. **Instruction files.** Start with `CLAUDE.md` / `AGENTS.md`. When the file
   crosses a size budget, refactor into modules. Tools like
   [golden-agents](https://github.com/bordenet/golden-agents) automate that
   split. The guidance is still authored for the *next* turn inside one
   product.
2. **Skills.** Extract repeatable procedures into skills. At enterprise
   scale the catalog balloons. Ownership of who edits which skill gets
   unclear. Skills still fire inside one session's context window.
3. **Vendor memories.** Claude, Codex, Cursor, and others persist facts
   across turns. Useful. Still mostly in-band: the agent that is busy doing
   the task is also the one deciding what to remember, and it cannot see
   yesterday's identical failure on another product.
4. **Dreaming (offline).** A separate pass reviews transcripts after the
   fact, finds recurring frustration, and proposes curated updates to
   memories and skills. That is what spindle is for.

## Catalog, not a single file

Treat memories and skills like a library that needs a catalog. Corporate
standards, team norms, and personal habits sit at different layers. Someone
has to curate that catalog over time. Spindle is the local curator for one
engineer's multi-agent day: static review of sessions, isolation of
recurring problems, and proposed enrichment of the catalog.

## Cross-product by design

Many people run more than one coding agent on purpose (Claude Code, Codex,
Cursor, Grok Build). Each product has its own memory and skill stores. A
fix that lands for Claude should not stay trapped there. Spindle's job is
to make a reviewed improvement portable: propose the same class of change
for the other agents after evidence shows the pattern is real.

## Orchestrator fleets

When a frontier model orchestrates cheaper child workers, the expensive
model should not absorb every repair. Frustration spikes when the
orchestrator keeps redoing work the workers should have learned. Spindle
reviews those sessions offline and proposes memory or skill updates so the
fleet improves overnight instead of relearning in the next expensive turn.

Spindle does not replace `CLAUDE.md`. It sits beside it: offline dreaming
over the transcripts those instruction files alone cannot see.
