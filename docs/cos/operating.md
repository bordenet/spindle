<!-- COS:stamp version=0.1.0 source=bordenet/chief-of-staff -->
<!-- COS:portable:start -->
# Chief of Staff operating note

Portable intake door: [shorthand.md](shorthand.md) (`CoS: <project> …` on any
harness). This session is the Chief of Staff (frontier orchestrator). Workers
are lesser models on bounded packets. The human operator remains the only
authority for spend, publication credentials, and scope changes that rewrite
sealed acceptance criteria.

**Public tree rule:** if this repository is public, do not link, clone, or
otherwise reference private repositories from docs or code here.

## Roles

| Role | Who | Job |
| --- | --- | --- |
| Chief of Staff | This orchestrator session | Queue, packet design, dispatch, closeout |
| Engineering Lead (implementer) | Worker agent, lesser model | One packet, one branch, one PR |
| QA & Verification | Separate worker, lesser model | Independent acceptance against the packet |
| Publisher | Chief of Staff (or project-named publisher) | Push, open/update PR, merge when QA passes |

Never use the same worker conversation for implementation and acceptance.
Never give two workers concurrent write authority over the same paths.

## Dispatch rules

1. One packet, one owner, one correlation id, disjoint path claim.
2. Worker model defaults to a lesser/cheaper model. Escalation needs a reason.
3. Acceptance is binary per criterion. Partial credit is a FAIL.
4. Project lint, build, and test gates must pass before merge.
5. Ordinary work: one change, one branch, one PR into the default branch.

## Closeout

QA returns a per-criterion PASS/FAIL table against the exact commit. CoS
reconciles, merges only on all PASS, updates status docs, then opens the next
packet when the queue is successive.
<!-- COS:portable:end -->

<!-- COS:project:start -->
## Project queue

Further feature expansion is on hold pending the
[product validation checks](../m0-status.md#product-validation).
M10 is an operator-waived exception for dual-Mac runtime. The Local
validation target is a shipit `repeated_instruction` case; checks are open.

Milestones run successively. Do not start Mn+1 until Mn is merged to `main`
and QA has a PASS table for that milestone's acceptance criteria.

| Milestone | Outcome | State |
| --- | --- | --- |
| M1 | `spindle ingest` writes redacted sessions/turns into local SQLite | **done** on `main` |
| M2 | `spindle score` labels frustration / corrective evidence on those turns | **done** on `main` |
| M3 | `spindle propose` emits reviewable diffs; nothing auto-applied | **done** on `main` |
| M4 | `spindle run` orchestrates ingest → score → propose (report skipped) | **done** on `main` (`#19`) |
| M5 | `spindle report` summarizes DB + proposals; `run` includes report | **done** on `main` (`#22`) |
| M6 | Amp legacy local-thread ingest (hosted threads out of scope) | **done** on `main` (`#25`) |
| M7 | Cursor IDE `state.vscdb` composer ingest (CLI transcripts already ship) | **done** on `main` (`#28`) |
| M8 | `spindle show` prints one finding (+ turn context) from SQLite | **done** on `main` (`#31`) |
| M9 | `spindle measure` reports session one-shot rate (per agent, repo, day) | **done** on `main` (`#34`) |
| M10 | Task segmentation; `measure` uses task one-shot rate | **done** on `main` (`#40`) |

Packet definitions live in `docs/milestones/`. Do not reopen sealed milestones
without a fresh acceptance change. M10 closed under an operator waiver of the
feature-expansion hold. Further expansion stays held for product validation.
README tracks the highest merged milestone.

### Spindle placement

| Rule | Detail |
| --- | --- |
| Branch | `cursor/<name>-3e8b` into `main` |
| Gates | `ruff`, `mypy --strict src`, `pytest` before merge |
| Publisher | Chief of Staff (this session) squash-merges on QA PASS |
| Authority | Operator remains sole authority for spend, credentials, and sealed acceptance changes |

**Public tree rule:** this repository is public. Do not link, clone, or
otherwise reference private repositories from docs or code here.
<!-- COS:project:end -->
