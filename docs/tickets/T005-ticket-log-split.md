---
id: T005
epic: E00
status: done
depends_on: []
ui: false
risk: [io]
---
## Goal
A ticket holds only its latest `## Verify` round; earlier rounds move automatically to `docs/logs/T<nnn>.md`
(decision 0001 D5). guard_diff's line budget ignores `docs/` churn, so ticket/log growth never trips it.

## Out of scope
- Other repeated sections (`## Build notes (revision ...)`): D5 names only Verify.
- Rotation after a Bash write to a ticket (`cat >>`): the next Edit/Write of that ticket rotates it.
- Backfilling existing tickets in one sweep: each rotates on its next Edit/Write.
- Symlinked log files: threat model is a sloppy builder (0001 non-goals); T011 tracks the symlink class.

## Assumptions
- [x] A1 hooks/post_tool.py does it: after an Edit/Write/MultiEdit to `docs/tickets/T*.md`, every `## Verify...` section except the last is removed from the ticket and appended to `docs/logs/<id>.md`, before the ready/done checks run.
- [x] A2 `<id>` is frontmatter `id`, else the filename prefix before the first `-`.
- [x] A3 A Verify section is a line starting `## Verify` followed by end of line or a space (`## Verify 2026-12-02 (after fix round 1)` yes, `## Verification` no), running to the next `## ` heading or end of file.
- [x] A4 Moved sections are appended verbatim, oldest first, to the log; a new log starts with `# <id> verify log`. Existing log content is never rewritten.
- [x] A5 Everything else in the ticket (frontmatter, other sections, their order) is unchanged; the hook stays silent (no block) on rotation.
- [x] A6 guard_diff's budget counts changed lines only in paths not under `docs/`; the `## Files` WARN rule and the FAIL checks are unchanged.
- [x] A7 The log lives in `docs/logs/`, committed with the ticket; nothing in skills/agents is told to read it.

## Edge cases
- 0 or 1 Verify sections -> S3 (no change, no log file)
- log already exists -> S2 (append, oldest first)
- repeated edits after rotation -> S1 (no duplicate in log)
- sections between/after Verify rounds (Build notes, Review) -> S4
- look-alike heading `## Verification` -> S5
- edit to a non-ticket file (docs/logs/T005.md itself, docs/backlog.md) -> S5
- docs/ churn over budget -> S6; non-docs over budget still warns -> S7
- Verify heading inside a fenced code block -> out of scope: tickets don't fence `## ` headings; wf.sections has the same rule
- concurrent edits -> out of scope: one session per ticket

## Files
budget: 200
- hooks/post_tool.py
- tools/wflib.py
- tools/guard_diff.py

## Reuse
- tools/wflib.py:41 `sections()` heading rule (name before date) -> follow the same `## ` split
- tools/gate.py:43 `last_section()` -> the done gate already reads only the last Verify; unchanged
- hooks/post_tool.py:83 `track_ticket()` -> entry point; rotate before the status checks
- tools/wflib.py:68 `append_section()` / `read()` -> reuse for ticket I/O where they fit
- tools/guard_diff.py:103-113 budget loop -> filter `docs/` out of `src` for the count only

## Dependencies
none

## Scenarios
Scenario: S1 Second Verify round moves the first one to the log
  Given ticket T900 with `## Verify 2026-12-01` (RESULT S1: fail) followed by `## Verify 2026-12-02` (RESULT S1: pass)
  When the PostToolUse hook runs for an Edit of that ticket, and then again for a second Edit
  Then the ticket contains only the 2026-12-02 Verify section, and docs/logs/T900.md contains the 2026-12-01 section exactly once
  Fails if: both Verify sections stay in the ticket, the log is missing, or the second hook run appends the round again

Scenario: S2 Several old rounds append to an existing log, oldest first
  Given docs/logs/T900.md already holding `# T900 verify log` and an older round, and a ticket with three Verify sections A, B, C
  When the hook runs for a Write of the ticket
  Then the log holds its old content unchanged, then A, then B; the ticket keeps only C
  Fails if: the old log content is overwritten, A/B are out of order, or C leaves the ticket

Scenario: S3 One or no Verify section leaves everything alone
  Given ticket T900 with exactly one Verify section, and ticket T901 with none
  When the hook runs for an Edit of each
  Then both tickets are byte-identical to before and no docs/logs/ file exists
  Fails if: a ticket changes or an empty log file is created

Scenario: S4 Other sections keep their place
  Given a ticket ordered Goal, Verify 1, Build notes (revision), Verify 2, Review
  When the hook runs for an Edit of the ticket
  Then the ticket reads Goal, Build notes (revision), Verify 2, Review with their bodies unchanged, and frontmatter unchanged
  Fails if: Build notes or Review are moved to the log, reordered, or altered

Scenario: S5 Look-alike headings and non-ticket files are ignored
  Given a ticket with `## Verification notes` and one `## Verify 2026-12-02` section, and a docs/backlog.md containing two `## Verify` headings
  When the hook runs for an Edit of the ticket and for an Edit of docs/backlog.md
  Then neither file changes and no log is written
  Fails if: `## Verification notes` is treated as a Verify round, or a non-ticket file is rotated

Scenario: S6 docs/ churn does not count toward the budget
  Given a ticket with `budget: 50` and `## Files` listing tools/x.py, and a branch that adds 10 lines to tools/x.py and 300 lines under docs/
  When guard_diff.py checks the ticket
  Then no `changed lines in non-test files` WARN is printed
  Fails if: the WARN appears (docs/ lines counted)

Scenario: S7 Non-docs churn still counts
  Given the same ticket and a branch that adds 60 lines to tools/x.py and 300 lines under docs/
  When guard_diff.py checks the ticket
  Then it prints `WARN <n> changed lines in non-test files, budget 50` with n counting only tools/x.py (60-61: the fixture rewrites its one original line)
  Fails if: no WARN, or the count includes the docs/ lines

## Base validation
TEST SHA: 5a75f69
TESTS: features/test_T005_ticket_log_split.py
RESULT S1: fail   (base; expected: both Verify sections stay in the ticket, log missing)
RESULT S2: fail   (base; expected: log missing A/B, C/A/B not moved)
RESULT S3: pass   (base; no-op scenario, passes trivially: nothing rotates today; regression guard)
RESULT S4: fail   (base; expected: Verify 1 stays, ticket unchanged)
RESULT S5: pass   (base; no-op scenario, passes trivially; guards against over-eager rotation)
RESULT S6: fail   (base; expected: WARN 321 changed lines, docs/ counted)
RESULT S7: fail   (base; expected: count 371 includes docs/ lines)

## Build notes
Least sure about:
- tools/wflib.py:rotate_verify: span detection treats any `## ` heading as the end of a Verify section; log header/blank-line spacing.
- hooks/post_tool.py:track_ticket: rotation rewrites the ticket on every Edit/Write before status checks.

## Verify 2026-12-05
RESULT S1: pass
RESULT S2: pass
RESULT S3: pass
RESULT S4: pass
RESULT S5: pass
RESULT S6: pass
RESULT S7: pass
GUARD: 0 fail, 0 warn
CHANGED: hooks/post_tool.py tools/guard_diff.py tools/wflib.py
RUN test: pass
RUN lint: pass
(features/test_T005_ticket_log_split.py run directly: 7 tests OK; run_verb test covers tests/ only, 71 OK)
SMOKE T005: not configured (exit 2)
Checks: sast/boundaries/dupes/mutate not configured
NOTE security (risk: io): tools/wflib.py rotate_verify builds docs/logs/<id>.md from ticket frontmatter `id` without confining the path; an id containing `../` could write outside docs/logs. Ticket author is the trusted party (0001 non-goals), so not a failure.
BREAK fenced heading: a `## Verify` line inside a ``` fence is parsed as a heading; rotate_verify cuts the fence in half -> T013

## Review
- tools/wflib.py:68 - rotate_verify writes docs/logs/<id>.md from frontmatter `id`, path unconfined (risk: io; verifier NOTE)
- hooks/post_tool.py:90 - rotation now rewrites the ticket on every Edit/Write before ready/done checks
- tools/wflib.py:68 - section end = any `## ` heading, no fence tracking -> T013
- tools/guard_diff.py:107 - budget filter excludes docs/; Files WARN and FAIL checks untouched
