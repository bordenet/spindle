# Spindle Chief of Staff operating note

Adapted from [bordenet/shipit](https://github.com/bordenet/shipit) CoS /
Program Coordinator practice for this smaller MIT repo. The portable intake
door is documented in [shorthand.md](shorthand.md): start a directive with
`CoS: spindle …` on any harness.

This session is the Chief of Staff (frontier orchestrator). Workers are
lesser models on bounded packets. Matt remains the only authority for spend,
publication credentials, and scope changes that rewrite the milestone
acceptance criteria.

## Roles

| Role | Who | Job |
| --- | --- | --- |
| Chief of Staff | This orchestrator session | Queue, packet design, dispatch, closeout |
| Engineering Lead (implementer) | Worker agent, lesser model | One milestone packet, one branch, one PR |
| QA & Verification | Separate worker, lesser model | Independent acceptance against the packet |
| Publisher | Chief of Staff (this session) | Push, open/update PR, squash-merge when QA passes |

Never use the same worker conversation for implementation and acceptance.
Never give two workers concurrent write authority over the same paths.

## Queue

Milestones run successively. Do not start Mn+1 until Mn is merged to `main`
and QA has a PASS table for that milestone's acceptance criteria.

| Milestone | Outcome |
| --- | --- |
| M1 | `spindle ingest` writes redacted sessions/turns into local SQLite |
| M2 | `spindle score` labels frustration / corrective evidence on those turns |
| M3 | `spindle propose` emits reviewable diffs; nothing auto-applied |

Packet definitions live in `docs/milestones/`.

## Dispatch rules

1. One packet, one owner, one correlation id, disjoint path claim.
2. Worker model defaults to a lesser/cheaper model. Escalation needs a reason.
3. Acceptance is binary per criterion. Partial credit is a FAIL.
4. CI / local `ruff`, `mypy --strict src`, and `pytest` must pass before merge.
5. Ordinary work: one change, one branch `cursor/<name>-3e8b`, one PR into `main`.

## Closeout

QA returns a per-criterion PASS/FAIL table against the exact commit. CoS
reconciles, merges only on all PASS, updates milestone status docs, then opens
the next milestone packet.
