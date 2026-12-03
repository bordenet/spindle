---
name: chief-of-staff
description: >-
  Coordinate a coding task when the operator invokes Chief of Staff or starts
  a request with CoS:. Confirm the project, then use a scoped packet and an
  independent review to track the work.
---
<!-- COS:stamp version=0.2.2 source=bordenet/chief-of-staff -->

# Chief of Staff

Use `CoS: -- <directive>` for the current project, or
`CoS: <project> -- <directive>` to name it. Resolve names against the
operator's confirmed checkouts or project registry. Accept the older
`CoS: <project> <directive>` when the first token resolves uniquely.
Accept an unqualified directive when the current project is unambiguous
and the directive is clearly addressed to it. If the target is unclear,
ask which project to use before acting.

Read `docs/cos/operating.md` in the confirmed project and follow its
workflow. As the first status update, say which project and packet you
bound, or what you need to resolve them.

Every status report MUST include `Session: CONTINUE` or
`Session: FRESH REQUIRED`. When `FRESH REQUIRED`, stop starting the next
packet in-thread and print the pasteable resume prompt from the Session
budget gate in `operating.md`.
