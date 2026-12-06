# 0006 Trust boundary and breaker gate
status: accepted (user, 2026-12-06)

## Context
Since 2026-11-28 every ticket has been about the plugin itself; 43 of 91 backlog rows are BREAK findings, mostly
crafted inputs no real caller produces (Unicode digits in ticket ids, form feeds in line counts, fenced `none` lines).
The build skill files every BREAK as a row ("never filter"), so the breaker is an unbounded work generator, and with
no stated trust boundary /ticket hardens internal tools against hostile input (T061: 123-line ticket, two design
questions, for argv parsing whose only callers are our own scripts).

## Decision
D1 Trust boundary (invariant in docs/architecture.md):
- Trusted: arguments passed by our own skills, tools and hooks; files the pipeline writes (tickets, backlog, ledger,
  harness); Claude Code hook JSON. Handle missing/empty values; don't harden against crafted content.
- Untrusted: anything the builder agent can touch around locked acceptance tests (paths, links, test files), and
  ticket text edited by a person on GitHub.
D2 Breaker gate: every `BREAK` line names how a real input reaches it, `via <real caller | user command | builder |
GitHub edit>`. `tools/backlog.py add` refuses a finding without `via` (REASON, no row); /build records it under
`## Verify` with `-> no backlog`. The tool filters, not the model.
D3 One-pass triage of the open backlog under D1/D2: T072, T069, T067 dropped (no real caller); T062 kept (replay.py
misreads real `unittest -v` output); T081, T079, T083 merged into T078 (shared helpers); T074, T075, T076 parked
(size-only splits, no behaviour change; marked dropped, revive on demand).

## Consequences
The backlog shrinks from 11 planned rows to 3. Fewer rows from the breaker; findings without a reachable path stay
visible in the ticket's `## Verify` but cost nothing. Next: app work, with plugin changes pulled in only when app work
hits them. Done tickets are not revisited.
