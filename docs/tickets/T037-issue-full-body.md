---
id: T037
epic: -
status: done
depends_on: []
ui: false
risk: [io, serialization]
---
## Goal
`ghproject.py` sync pushes each ticket file's full text as its issue body, wrapped in fixed markers so T038 can pull it back byte-exact. Backlog rows without a ticket file keep today's goal+link body (decision 0004).

## Out of scope
- Pulling issue bodies back into files (T038), pull points (T039), docs/decision wording (T040).
- Issue titles, board columns, labels, close/reopen: unchanged.
- Choosing between several marker pairs inside one body: T038's parser owns extraction.

## Assumptions
- [x] A1 Markers are the exact lines `<!-- workflow:ticket:start -->` and `<!-- workflow:ticket:end -->`; the body is `<!-- workflow:ticket:start -->\n` + file text + `\n<!-- workflow:ticket:end -->` + a one-line note after the end marker saying the text between the markers is the ticket. T038 extracts the text between the first start line's newline and the `\n` before the last end marker.
- [x] A2 "Byte-exact" means the file's decoded UTF-8 text with no newline translation: CRLF stays CRLF, a missing final newline stays missing, trailing spaces stay (read bytes, not `read_text()`, which folds CRLF).
- [x] A3 GitHub's issue body limit is 65536 characters. A body that would exceed it falls back to the goal+link body and prints `WARN T<nnn>: ticket too large for issue body (<n> chars)` on stdout; sync still exits 0 and handles other tickets.
- [x] A4 Change detection stays as it is (compare against last pushed body in github-sync.json): any byte change in the ticket file edits the issue once; an unchanged file makes no `gh` call.
- [x] A5 Obsolete tickets stay closed with no body change (current behavior). Ticket files without a backlog row also get the full body.
- [x] A6 Existing issues created with the old goal+link body get the full body on the next sync (their body differs from the last pushed one); no migration step.

## Edge cases
- row without ticket file -> S1 (merged from S2: a pure regression guard cannot fail on base)
- ticket edited after first sync / unchanged -> S3
- CRLF line endings, no final newline, trailing spaces -> S4
- body over GitHub limit -> S5
- ticket with no backlog row -> S1 (A5)
- empty ticket file -> out of scope: /ticket always writes frontmatter; an empty body between markers is still valid
- ticket text containing a marker line -> out of scope: T038's extraction (first start, last end) owns it
- non-UTF-8 ticket file -> out of scope: tickets are written by the plugin as UTF-8; decode errors are an OSError-class failure reported like any sync error
- concurrent syncs -> out of scope: single-user, sync runs from /wrap

## Files
budget: 120
- tools/ghproject.py

## Reuse
- tools/ghproject.py:58 `desired()` builds the body -> extend
- tools/ghproject.py:119 `sync()` change detection via github-sync.json -> use unchanged
- tools/render_status.py:88 BOARD:START/END marker replace -> pattern only (inline, not a helper; T037 only wraps, never extracts)
- byte-exact read: none found (all reads use `read_text()`, e.g. tools/wflib.py:27) -> `read_bytes().decode("utf-8")` inline
- body length limit, `WARN <id>:` line: none found (guard_diff.py:141 prints `WARN <msg>`, id not leading) -> new, in ghproject.py

## Dependencies
none

## Scenarios
Scenario: S1 Ticket file text becomes the issue body between markers; rows without a file keep goal+link
  Given a backlog row T001 with ticket file docs/tickets/T001-login.md, a ticket file T009 with no backlog row, and a backlog row T002 with no ticket file
  When ghproject.py syncs
  Then T001's and T009's created issue --body contains `<!-- workflow:ticket:start -->\n` + the file's exact text + `\n<!-- workflow:ticket:end -->`, and T002's body starts with the row's goal, names `docs/backlog.md` (no ticket yet), and has no workflow:ticket marker
  Fails if: a ticket's body is still the goal + "Ticket: `docs/tickets/...`" summary, the text between markers differs from the file, or T002's body gains a marker or loses the goal/link text

Scenario: S3 Editing the ticket file updates the issue once
  Given a synced T001 ticket
  When a line is added to the ticket file and ghproject.py syncs twice
  Then the first sync runs exactly one `gh issue edit` for T001 whose --body holds the new text between markers, and the second sync runs no gh command
  Fails if: no edit is made, the edit carries the old text, or the unchanged second sync calls gh

Scenario: S4 Line endings and trailing whitespace survive byte-exact
  Given a ticket file with CRLF line endings, trailing spaces on a line, and no final newline
  When ghproject.py syncs
  Then the text between the markers in the issue body equals the file's bytes decoded as UTF-8, with every `\r\n` kept and no newline added before the end marker's own `\n`
  Fails if: CRLF becomes LF, trailing spaces are stripped, or a final newline is added

Scenario: S5 Oversized ticket falls back with a warning
  Given a ticket file T001 larger than 65536 characters and a normal ticket T003
  When ghproject.py syncs
  Then T001's issue body is the goal+link body without markers, stdout has `WARN T001: ticket too large for issue body (<n> chars)`, T003 still gets its full-text body, and the exit code is 0
  Fails if: an over-limit body is sent, no WARN line is printed, sync exits non-zero, or T003 is skipped

## Base validation
TEST SHA: 5be7757
TESTS: features/test_T037_issue_full_body.py
RESULT S1: fail   (base; body is goal+link summary, no markers)
RESULT S2: pass   (base; regression guard: base already keeps goal+link, so it cannot fail before the change; fails only if the build adds markers to or drops the goal from rowless-ticket bodies)
RESULT S3: fail   (base; no gh issue edit made for ticket-file change)
RESULT S4: fail   (base; body has no ticket text)
RESULT S5: fail   (base; no WARN line printed)

TEST SHA: c345c19
TESTS: features/test_T037_issue_full_body.py
RESULT S1: fail   (base; body is goal+link summary, no markers)
RESULT S3: fail   (base; no gh issue edit made for ticket-file change)
RESULT S4: fail   (base; body has no ticket text)
RESULT S5: fail   (base; no WARN line printed)

## Build notes
Least sure about:
- tools/ghproject.py:~85 oversize check counts the whole body (markers + note) against 65536, while the WARN prints the file's char count.
- tools/ghproject.py:~88 WARN prints on every sync while the ticket stays oversized (desired() runs each time).

## Verify 2026-12-05
RESULT S1: pass
RESULT S3: pass
RESULT S4: pass
RESULT S5: pass
(acceptance run: python3 -m unittest features.test_T037_issue_full_body -> 4 tests OK; features/ is not in the harness test verb's `discover tests`)
GUARD: 0 fail, 1 warn
WARN .claude/github-project.json: not in ## Files
RUN test: pass
RUN lint: pass
SMOKE: not configured (add `smoke:` to .claude/verify-harness.yaml) (exit 2 acceptable)
Checks: sast/boundaries/dupes/mutate all empty, skipped.
Security (risk io, serialization): tools/ghproject.py desired() reads a ticket file under repo root, body passed as a gh argument; no concrete issue.
NOTE: WARN for oversized ticket repeats on every sync (builder-noted); reported oversize check counts body+markers but WARN prints file chars.

## Review
- tools/ghproject.py:85 - risk io/serialization: `read_bytes().decode("utf-8")` is the byte-exact contract T038 relies on; a non-UTF-8 file already crashes earlier in `wf.read()` (pre-existing, out of scope)
- tools/ghproject.py:86 - marker strings and the trailing note define the format T038 must parse; changing either breaks pull-back
- tools/ghproject.py:88 - WARN prints from inside `desired()` on every sync while a ticket stays oversized, and reports the file's length, not the body's (builder's least-sure item)
- tools/ghproject.py:81 - the "edits ... are overwritten" footer now only appears on goal+link bodies; T040 rewrites that wording
- .claude/github-project.json - off-plan: issue-number bookkeeping written by render_status's sync, not code
