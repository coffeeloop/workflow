---
id: T040
epic: E00
status: done
depends_on: [T039]
ui: false
risk: []
---
## Goal
Decision 0004 is accepted and the docs say so: a ticket's GitHub issue is its record, docs/tickets/*.md is the local copy pulled from it. No shipped doc still tells a reader that ticket files are the source of truth or that GitHub edits are overwritten.

## Out of scope
- Behavior changes to tools/ghproject.py (T037-T039 shipped them); only its docstring changes.
- The user's own ~/.claude/CLAUDE.md (outside the repo; flagged in STATUS).
- History: docs/tickets/*, docs/backlog.md, CHANGELOG, ledger and earlier decisions keep their wording.

## Assumptions
- [x] A1 docs/design.md never states the file-truth rule (grep: no "source of truth", "overwrit", "mirror"), so it needs no edit; the backlog row named it by mistake.
- [x] A2 The repo CLAUDE.md (the shipped global agreement) line `Source of truth: ... docs/tickets/*.md ...` is in scope: it is the same rule. Tickets move to "record: the ticket's GitHub issue; docs/tickets/*.md is the local copy"; backlog, epics and features stay files.
- [x] A3 WF_NO_GITHUB=1 (file-only mode) must stay documented in ghproject.py and README, as 0004's Consequences say.
- [x] A4 Accepting 0004 = its `status:` line reads `accepted` (with who/when), matching 0003's format; "proposed" no longer appears on it.
- [x] A5 Tests check wording with case-insensitive substring/regex on the files, not exact sentences, so the builder can phrase freely.

## Edge cases
- WF_NO_GITHUB mention lost while rewriting -> S1, S2 assert it stays.
- Stale phrase survives in another shipped doc -> S5 sweeps README, CLAUDE.md, tools/, skills/, agents/, hooks/, templates/.
- Protected fields (status, TEST SHA/TESTS) not mentioned, reader thinks any GitHub edit sticks -> S2.
- History files still quoting the old rule -> out of scope (record of the past), excluded from S5.

## Files
budget: 60
- tools/ghproject.py
- README.md
- CLAUDE.md
- docs/decisions/0004-github-issue-record.md

## Reuse
- docs/decisions/0003-auto-approve-assumptions.md:2 status-line format -> use for 0004
- tools/ghproject.py:7-9 `--pull` docstring already describes the merge -> keep, only replace line 13
- none needed beyond that (searched: "source of truth", "overwrit", "WF_NO_GITHUB", "record")

## Dependencies
none

## Scenarios
Scenario: S1 ghproject.py docstring names the issue as the record
  Given tools/ghproject.py
  When its module docstring is read
  Then it says the GitHub issue is the ticket's record and docs/tickets/*.md a local copy, and still mentions WF_NO_GITHUB=1
  Fails if: the docstring still says "files are the source of truth" or "overwritten", or drops WF_NO_GITHUB

Scenario: S2 README board section explains the issue record
  Given README.md
  When the GitHub board section is read
  Then it says the issue is the record, GitHub edits are pulled back into docs/tickets/, `status:` and TEST SHA/TESTS edits on GitHub are refused, and WF_NO_GITHUB=1 is still documented
  Fails if: README still says "ticket files are the source of truth" or "edits on the board are overwritten", or omits the refused fields

Scenario: S3 CLAUDE.md points tickets at their issue
  Given the repo CLAUDE.md
  When the Project memory section is read
  Then tickets' record is their GitHub issue with docs/tickets/*.md as local copy; docs/backlog.md stays listed as a file source
  Fails if: CLAUDE.md still lists docs/tickets/*.md as source of truth

Scenario: S4 decision 0004 accepted
  Given docs/decisions/0004-github-issue-record.md
  When its status line is read
  Then it reads `status: accepted` with who and date
  Fails if: the status line still says "proposed"

Scenario: S5 no shipped doc keeps the old rule
  Given README.md, CLAUDE.md and every file under tools/, skills/, agents/, hooks/, templates/
  When searched case-insensitively for "files are the source of truth", "ticket files are the source of truth" and "edits made on the board are overwritten"/"edits on the board are overwritten"
  Then no match
  Fails if: any match remains

## Base validation
TEST SHA: 20b1a67
TESTS: features/test_T040_issue_record_docs.py
RESULT S1: fail   (base; docstring lacks issue-as-record wording; expected: docstring still says files are the source of truth / drops WF_NO_GITHUB)
RESULT S2: fail   (base; README board section lacks issue-as-record wording; expected: still says ticket files are the source of truth)
RESULT S3: fail   (base; CLAUDE.md Project memory has no GitHub issue mention; expected: still lists docs/tickets/*.md as source of truth)
RESULT S4: fail   (base; status line is "proposed ... accepted by T040"; expected: still says proposed)
RESULT S5: fail   (base; old phrases remain in README and tools/ghproject.py; expected: match remains)

## Build notes
Least sure about:
- README.md:472-474 wording of the refused-fields sentence (matches --pull docstring behavior)
- CLAUDE.md:6-7 split of tickets from the Source of truth list

## Verify 2026-12-05
RESULT S1: pass
RESULT S2: pass
RESULT S3: pass
RESULT S4: pass
RESULT S5: pass
GUARD: 0 fail, 0 warn
CHANGED: CLAUDE.md README.md tools/ghproject.py
RUN test: pass
RUN lint: pass
typecheck/e2e: not configured
SMOKE: not configured (add `smoke:` to .claude/verify-harness.yaml)
Acceptance: python3 -m unittest discover -s features -p "test_T040*.py": 5 tests OK
Checks: none configured. Security: risk empty, skipped.
BREAK stale shipped text: tools/ghproject.py:94-95 fallback issue body still says "edits on this issue's board card are overwritten" -> T050

## Review
- tools/ghproject.py:94 - fallback issue body still states the old overwrite rule; runtime text, not covered by S5 -> T050
- CLAUDE.md:6 - shipped global agreement (symlinked as ~/.claude/CLAUDE.md); tickets split out of the Source of truth list, read on every request
- README.md:472 - refused-fields wording must match ghproject.py --pull behavior (builder least sure)
- docs/decisions/0004-github-issue-record.md:2 - status flipped to accepted; check who/date
