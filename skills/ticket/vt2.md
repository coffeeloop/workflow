# VT/2 reference — TODO

Source skill `write-verifiable-ticket` was not found on this machine. Paste or copy its
SKILL.md here, then apply the adaptations from the handoff:

- Jira/Atlassian MCP -> `docs/tickets/T-xxx.md` (frontmatter + VT/2 block); read-back = file write.
- `PARENT:` = epic ID; epics use the same format with end-to-end journey scenarios; tickets tag scenarios `@E01-S2`.
- Base validation = Sonnet subagent writing real committed tests; test SHA recorded in ticket.
- DELEGATE steps resolve by name from the ticket's [BINDINGS] at run time; on base marked `(weak: delegate absent)`.
- Jira comments ([CLARIFICATION NEEDED], [BINDINGS], tester results) = sections appended to the ticket.
- Status in frontmatter; "Ready For Release" = `status: done` after regression rerun.
- Dry run: `BASE <SHA>: NOT RUN (dry run)`.

Conventions render_status.py relies on (adjust to match VT/2 once pasted):
- Scenario header line: `Scenario: <ID> <title>` or `SCENARIO <ID>`
- Result line (appended by /verify): `RESULT <ID>: pass|fail|not run`
