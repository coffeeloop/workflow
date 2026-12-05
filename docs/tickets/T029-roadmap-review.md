---
id: T029
epic: -
status: done
depends_on: []
ui: false
risk: [input]
---
## Goal
When /roadmap runs on an existing backlog (design approved, no new link), it reviews the planned rows: `backlog.py review` lists groups of alike planned rows, /roadmap proposes merges, drops and a new order, and on the user's OK `backlog.py merge` marks the merged rows `dropped` with "merged into T<nnn>" and widens the surviving row's goal. Rows are never renumbered.

## Out of scope
- Reordering rows from the tool: /roadmap moves rows by hand after the user's OK (the order is a judgment call, not a rule).
- Merging rows that are `ticketed`, `done` or already `dropped`/`obsolete`.
- Fuzzy or semantic similarity: the tool groups on exact shared keys; /roadmap's model judges focus.
- Changing ticket files or GitHub issues (ghproject sync already closes `dropped` rows, T059).

## Assumptions
- [x] A1 Two planned rows are alike when they share a source `(from T<id>)` or a file path (a token like `tools/ghproject.py`, ending in .py/.md/.mjs/.json/.yaml/.yml). One `ALIKE <ids>: <key>` line per key with 2+ planned rows, ids in backlog order, lines sorted by key. Keys are reported separately, never joined across keys.
- [x] A2 `review` only considers rows whose status is `planned` (case-insensitive). No group -> a single `ALIKE none` line, exit 0.
- [x] A3 `merge <survivor> <id>... [--goal "<text>"]`: each merged row gets status `dropped` and `; merged into <survivor>` appended to its goal (the T009/T015 wording). With `--goal`, the survivor's goal cell becomes that text (whitespace collapsed, `|` escaped like `add`). Output: one `MERGED <id> -> <survivor>` line per row, plus `GOAL <survivor>: <text>` when widened, exit 0.
- [x] A4 Every id in `merge` (survivor and merged) must exist and be `planned`. The survivor may not also be in the merged list. Any violation -> `REASON <id>: <why>` and exit 1, the file is left byte-identical (all checks run before any write). Repeated merged ids are deduplicated.
- [x] A5 Cells are found by the header names (id, goal, status), as in ghproject.backlog_rows. backlog.py re-implements this small split because tools may not import each other (docs/architecture.md Layers). Row order, row count and every id stay the same.
- [x] A6 No backlog table -> `REASON no backlog table in docs/backlog.md`, exit 1, for both subcommands (same message as `add`).
- [x] A7 /roadmap's Revising section runs `backlog.py review`, proposes merges/drops/order in chat, and runs `backlog.py merge` only after the user's OK. Dropping a non-alike obsolete row stays a manual status edit to `dropped` with a reason.

## Edge cases
- no backlog table -> S3
- no alike rows -> S3
- alike rows where one is done/ticketed -> S2 (excluded from groups)
- merge a ticketed/done/unknown id, or survivor in merged list -> S5
- duplicate ids in merge args -> A4, deduplicated, covered in S4
- `|` in --goal -> S4
- concurrent /roadmap runs -> out of scope: single user, one session edits the backlog

## Files
budget: 200
tools/backlog.py
skills/roadmap/SKILL.md

## Reuse
- tools/backlog.py:27 `add()` row detection and `|` escaping -> reuse in the same module
- tools/backlog.py:46 `main()` argparse -> extend choices with review, merge
- tools/ghproject.py:47 `backlog_rows()` header-keyed split -> copy the pattern (no cross-tool import, architecture Layers)
- no existing writer for a row's status/goal cell, no parser for `(from T<id>)` (searched: backlog, dropped, obsolete, set_field, from T)

## Dependencies
none

## Scenarios
Scenario: S1 Review groups planned rows from the same source
  Given a backlog with planned rows T014-T018 each ending in `(from T006)` and one unrelated planned row
  When `backlog.py review` runs
  Then it prints `ALIKE T014 T015 T016 T017 T018: from T006` and exits 0
  And the unrelated row's id appears in no ALIKE line
  Fails if: no ALIKE line lists exactly T014-T018 under key `from T006`

Scenario: S2 Review groups by shared file path and skips non-planned rows
  Given planned rows T057 and T060 naming `tools/ghproject.py`, and a done row T041 naming `tools/ghproject.py`
  When `backlog.py review` runs
  Then it prints `ALIKE T057 T060: tools/ghproject.py`
  And T041 appears in no ALIKE line
  Fails if: the line is missing, or it includes T041

Scenario: S3 Nothing alike, or no backlog
  Given a backlog whose planned rows share no source or path
  When `backlog.py review` runs
  Then it prints exactly `ALIKE none` and exits 0
  And given a repo with no backlog table, `review` prints `REASON no backlog table in docs/backlog.md` and exits 1
  Fails if: output differs, or exit code is not 0 / 1 respectively

Scenario: S4 Merge drops rows into the survivor without renumbering
  Given planned rows T014-T018
  When `backlog.py merge T014 T015 T016 T016 --goal "--window validation a|b"` runs
  Then T015 and T016 have status `dropped` and goals ending `; merged into T014`
  And T014's goal is `--window validation a\|b` and its status stays `planned`
  And it prints `MERGED T015 -> T014`, `MERGED T016 -> T014` (once each), `GOAL T014: --window validation a|b`, exit 0
  And the ids and order of all rows are unchanged, the same number of rows
  Fails if: any row is renumbered, removed or reordered, a merged row is not `dropped` with the suffix, or the survivor goal is not replaced

Scenario: S5 Merge refuses rows that are not planned
  Given T014 planned, T041 done, T029 ticketed
  When `backlog.py merge T014 T041`, `merge T029 T014`, `merge T014 T999` and `merge T014 T014` each run
  Then each prints a `REASON ` line naming the offending id and exits 1
  And docs/backlog.md is byte-identical after each
  Fails if: any of them exits 0 or changes the file

Scenario: S6 /roadmap revising runs the review before proposing
  Given skills/roadmap/SKILL.md
  When its `## Revising` section is read
  Then it runs `backlog.py review` and runs `backlog.py merge` only after the user's OK
  And it still says rows are never renumbered
  Fails if: the Revising section names neither `backlog.py review` nor `backlog.py merge`

## Base validation
TEST SHA: cc402a96d27c3564fdda01c0c3c7f58a44e9ca7f
TESTS: features/test_T029_roadmap_review.py
RESULT S1: fail   (base; expected: no ALIKE line lists exactly T014-T018 under key `from T006`)
RESULT S2: fail   (base; expected: the line is missing)
RESULT S3: fail   (base; expected: output differs, exit code not 0 / 1)
RESULT S4: fail   (base; expected: merge unsupported, no row dropped)
RESULT S5: fail   (base; expected: no REASON line / exit code not 1)
RESULT S6: fail   (base; expected: Revising names neither backlog.py review nor merge)

TEST SHA: 68db7049b377ee364b6bd0df6a7ca5d6c01c233c
TESTS: features/test_T029_roadmap_review.py
RESULT S1: fail   (base 1f9e83a; expected: no ALIKE line lists exactly T014-T018 under key `from T006`)
RESULT S2: fail   (base; expected: the line is missing)
RESULT S3: fail   (base; expected: output differs, exit code not 0 / 1)
RESULT S4: fail   (base; expected: merge unsupported, no row dropped)
RESULT S5: fail   (base; expected: no REASON line / exit code not 1)
RESULT S6: fail   (base; expected: Revising names neither backlog.py review nor merge)
## Clarification
Answered 2026-12-05: the test is wrong, not the tool. Backlog ids are `T<nnn>` (3+ digits); the fixture must build T014..T018 (`f"T{n:03d}"`, test lines 47, 77, 85). Tool keeps ignoring 2-digit ids. New tests -> new TEST SHA pair below.


## Build notes
Least sure about:
- tools/backlog.py (review/merge): row-id parsing only accepts T<nnn>; 2-digit ids ignored by design.
- skills/roadmap Revising section: wording must keep naming backlog.py review and merge (S6).

## Verify 2026-12-05
RESULT S1: pass
RESULT S2: pass
RESULT S3: pass
RESULT S4: pass
RESULT S5: pass
RESULT S6: pass
GUARD: 0 fail, 0 warn
CHANGED: skills/roadmap/SKILL.md tools/backlog.py
RUN test: pass (tests/ 72 ok; full log .claude/workflow-state/logs/T029-test.log)
RUN lint: pass
Acceptance features.test_T029_roadmap_review: 8 ok; full features discover: 172 ok
SMOKE: not configured (exit 2)
Checks: sast/boundaries/dupes/mutate not configured, skipped
Security (risk: input): no issue; CLI reads only <root>/docs/backlog.md, ids matched by ^T\d{3,}$, no shell/eval/deserialization.
BREAKER: 13/14 probes held, no BREAK lines; OUT: --goal value starting with "--" rejected by argparse (cosmetic)
fix round 1: skills/roadmap/SKILL.md:37 calls `python3 tools/backlog.py`; docs/architecture.md invariant requires `python3 ${CLAUDE_PLUGIN_ROOT}/tools/backlog.py` (repo-relative path does not exist in user projects)

## Verify 2026-12-05 (re-verify after fix round 1)
RESULT S1: pass
RESULT S2: pass
RESULT S3: pass
RESULT S4: pass
RESULT S5: pass
RESULT S6: pass
GUARD: 0 fail, 0 warn
CHANGED: skills/roadmap/SKILL.md tools/backlog.py
RUN test: pass
RUN lint: pass
Acceptance features.test_T029_roadmap_review: 8 ok; full features discover: 172 ok; ruff: All checks passed
SMOKE: not configured (add `smoke:` to .claude/verify-harness.yaml) (exit 2)
Checks: none configured
Security (risk: input): no issue in prior verify; fix round only changed skill path text
Architecture: skills/roadmap/SKILL.md:37 now uses ${CLAUDE_PLUGIN_ROOT}/tools/backlog.py (matches docs/architecture.md:7,18)
BREAKER: round-1 probes (13/14 held, no BREAK) cover tools/backlog.py unchanged since; fix round 1 changed only skill path text.

## Review
- tools/backlog.py:90-118 merge - rewrites docs/backlog.md in place (risk: input); all refusals run before the write, CRLF normalized to LF on rewrite (breaker note).
- tools/backlog.py:103 --goal - argparse rejects a value starting with `--`; whitespace-only goal silently skips the widen (breaker notes, cosmetic).
- tools/backlog.py:73 review - path/source keys are exact-match heuristics; /roadmap's model filters false groups.
- skills/roadmap/SKILL.md:37 - one added line; uses ${CLAUDE_PLUGIN_ROOT} after fix round 1 (architecture invariant).
- tools/backlog.py table() - header-keyed split copied from ghproject.backlog_rows (tools may not import each other); duplicate of that pattern.
