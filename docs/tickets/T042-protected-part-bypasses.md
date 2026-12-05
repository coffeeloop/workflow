---
id: T042
epic: -
status: done
depends_on: []
ui: false
risk: [serialization, io]
---
## Goal
`ghproject.py --pull` never lets a GitHub edit change the ticket's `status:` or its `## Base validation` TEST SHA/TESTS pairs, whatever the edit's shape: deleting or duplicating the status line, deleting the frontmatter, deleting the section, recasing its heading, or adding such a section. Each prints one `REFUSED T<nnn>: ...` line, keeps the local value and pushes it back (breaker findings from T038; absorbs T043-T045; decision 0004).

## Out of scope
- When pull runs, offline wording: T039.
- Bare trailing `\r` join: T046.
- Pair edits under a heading the hooks don't read (e.g. `## Base validation notes`): hooks ignore it, so it is ordinary text (A4 of T038).
- Recasing the heading while the pairs stay equal: `wflib.sections` reads headings lowercased, so the hooks still see the pairs; it follows T038 A4.

## Assumptions
- [x] A1 Protected section = every `## ` unit whose name, normalized as `wflib.sections` does (date suffix stripped, trimmed, lowercased), is exactly `base validation`. That is precisely what the hooks read; duplicates are concatenated there, so all protected units on a side count together.
- [x] A2 Pair check: the ordered TEST SHA/TESTS lines across all protected units of the remote text are compared with those of the local text. Different (including remote has none while local has some, or local has none while remote has some) -> `REFUSED T<nnn>: ## Base validation TEST SHA/TESTS pairs are append-only, kept local` printed once; merged output drops every remote protected unit and carries every local protected unit unchanged (local heading, local bytes), placed where the first remote protected unit was, or in A4 order (local-only units appended) when the remote has none. Equal -> each protected unit follows T038 A4.
- [x] A3 Status: the merged preamble carries exactly one `status:` line, the local one. Every remote `status:` line is removed; the local line goes where the first remote one was, or, when the remote preamble has none, at the local line's index within the preamble. Other preamble edits follow T038 A4.
- [x] A4 Remote preamble with no frontmatter block (no `---` ... `---` at the start) while local has one: the local preamble is kept whole (otherwise status would not parse as frontmatter).
- [x] A5 REFUSED for status is printed once per pull when the remote status (first line's value; missing counts as a value) differs from local and from base (no base: from local), or when the remote has more than one `status:` line. Message unchanged: `REFUSED T<nnn>: status is set by the pipeline, kept <local value>`.
- [x] A6 The refused merge is written locally only if it differs from local, and pushed to the issue because it differs from remote (T038 A8). A second pull right after is a no-op.
- [x] A7 Local tickets without `status:` or without base validation: nothing to protect on that side beyond A2's comparison (local with no pairs refuses a remote that adds pairs; remote deleting a pair-less local section follows A4).

## Edge cases
- status line deleted on GitHub -> S1
- status line duplicated on GitHub (second one differs; frontmatter parse takes the last) -> S2
- frontmatter block deleted on GitHub -> S3
- `## Base validation` deleted on GitHub -> S4
- heading recased on GitHub with changed pairs -> S5
- section added on GitHub where none exists locally -> S6
- second `## Base validation` section added on GitHub with extra pairs -> S7
- heading with date suffix (`## Base validation 2026-12-05`) -> A1 normalization, covered by the same code path as S5/S7
- recased heading with equal pairs -> out of scope (hooks read lowercased)
- `Status:` recased key on GitHub -> wflib.read keys are case-sensitive; the pipeline-owned `status:` is still the local line (A3 removes only `status:` lines; the local line is restored if missing) -> covered by S1's path
- concurrent pulls -> out of scope: single-user tool (T038)

## Files
budget: 120
- tools/ghproject.py

## Reuse
- tools/ghproject.py:188 `units()`, :201 `STATUS`, :202 `PAIR`, :205 `merge_ticket()` -> extend the A6/A7 checks in place
- tools/wflib.py:62 `sections()` heading normalization (date strip + lower) -> mirror its rule for A1; tools/wflib.py:15 `FM` frontmatter regex -> reuse for A4
- features/test_T038_issue_pull.py / features/test_T041_no_final_newline.py fake-gh `Pull` fixture -> base tests on it
- searched: protected, REFUSED, base validation, status in tools/ and hooks/; no other merge or protection helper

## Dependencies
none

## Scenarios
Scenario: S1 Status line deleted on GitHub
  Given T001 (`status: ready`) synced, then on GitHub its `status:` line is deleted and `depends_on:` is changed to `[T002]`
  When `ghproject.py --pull` runs
  Then it prints `REFUSED T001: status is set by the pipeline, kept ready`, the ticket file's frontmatter reads `status: ready` and `depends_on: [T002]`, and the pushed issue body carries `status: ready`
  Fails if: the file has no `status:` line, or no REFUSED line is printed, or the issue body stays without status

Scenario: S2 Status line duplicated on GitHub
  Given T001 (`status: ready`) synced, then on GitHub a second line `status: done` is added at the end of the frontmatter
  When `ghproject.py --pull` runs
  Then it prints the status REFUSED line, the ticket file has exactly one `status:` line, `status: ready`, and its frontmatter parses (wflib.read) to status `ready`
  Fails if: `status: done` survives in the file, or the frontmatter parses to `done`, or no REFUSED line is printed

Scenario: S3 Frontmatter deleted on GitHub
  Given T001 (`status: ready`) synced, then on GitHub the whole `---` frontmatter block is deleted
  When `ghproject.py --pull` runs
  Then it prints the status REFUSED line and the ticket file starts with the local frontmatter unchanged, parsing to status `ready`
  Fails if: the file loses its frontmatter or its status, or no REFUSED line is printed

Scenario: S4 Base validation deleted on GitHub
  Given T001 with `## Base validation` holding `TEST SHA: abc` and `TESTS: features/test_x.py` synced, then on GitHub that section is deleted
  When `ghproject.py --pull` runs
  Then it prints `REFUSED T001: ## Base validation TEST SHA/TESTS pairs are append-only, kept local`, the file still holds the section with both lines, and the pushed issue body has it back
  Fails if: the section is removed from the file, or no REFUSED line is printed

Scenario: S5 Base validation heading recased with changed pairs
  Given T001 with `## Base validation` holding `TEST SHA: abc` synced, then on GitHub the heading becomes `## Base Validation` and the line becomes `TEST SHA: evil`
  When `ghproject.py --pull` runs
  Then it prints the pairs REFUSED line, the file holds `## Base validation` with `TEST SHA: abc`, and neither the file nor the pushed body contains `TEST SHA: evil`
  Fails if: `TEST SHA: evil` reaches the file, or both headings appear, or no REFUSED line is printed

Scenario: S6 Base validation added on GitHub where none exists locally
  Given T001 without `## Base validation` synced, then on GitHub `## Base validation\nTEST SHA: evil\nTESTS: features/test_x.py\n` is appended
  When `ghproject.py --pull` runs
  Then it prints the pairs REFUSED line, the file has no `## Base validation` section, and the pushed issue body has none either
  Fails if: the GitHub section is accepted into the file, or no REFUSED line is printed

Scenario: S7 Second Base validation section added on GitHub
  Given T001 with `## Base validation` holding `TEST SHA: abc` synced, then on GitHub a second `## Base validation` section holding `TEST SHA: evil` is appended, the first left untouched
  When `ghproject.py --pull` runs
  Then it prints the pairs REFUSED line, the file has exactly one `## Base validation` heading, and `TEST SHA: evil` is in neither the file nor the pushed body
  Fails if: the second section reaches the file, or no REFUSED line is printed

## Base validation
TEST SHA: 33ec2918159ef0c4d927e5ca6126da3679f21fa1
TESTS: features/test_T042_protected_part_bypasses.py
RESULT S1: fail   (base; expected: no REFUSED line printed)
RESULT S2: fail   (base; expected: no REFUSED line printed)
RESULT S3: fail   (base; expected: no REFUSED line printed)
RESULT S4: fail   (base; expected: no REFUSED line printed)
RESULT S5: fail   (base; expected: no REFUSED line printed)
RESULT S6: fail   (base; expected: no REFUSED line printed)
RESULT S7: fail   (base; expected: no REFUSED line printed)

## Build notes
Least sure about:
- tools/ghproject.py keep_status: status insertion index clamp when remote has no status line.
- tools/ghproject.py merge_ticket pair-refusal block: placement of local protected units.

## Verify 2026-12-05
GUARD: 0 fail, 0 warn
CHANGED: tools/ghproject.py
RESULT S1: pass
RESULT S2: pass
RESULT S3: pass
RESULT S4: pass
RESULT S5: pass
RESULT S6: pass
RESULT S7: pass
(features/test_T042_protected_part_bypasses.py 7 OK; T038 8 OK; T041 3 OK)
RUN test: pass (72 tests)
RUN lint: pass
typecheck: not configured
SMOKE: not configured (exit 0)
checks.sast/boundaries/dupes/mutate: all empty, skipped
Security (risk serialization, io): no concrete issue in tools/ghproject.py diff (no deserialization, no new IO, regex only).
BREAK S4 section deleted on GitHub (remote has no protected unit, local has one): local protected units are placed before the preamble, so the file no longer starts with frontmatter and status does not parse; merge_ticket `first` is None, same as the preamble key -> T047

fix round 1: BREAK -> T047 is a bug this ticket adds in S4's path (frontmatter displaced); fixing here

## Verify 2026-12-05 (round 2)
GUARD: 0 fail, 0 warn
CHANGED: tools/ghproject.py
RESULT S1: pass
RESULT S2: pass
RESULT S3: pass
RESULT S4: pass
RESULT S5: pass
RESULT S6: pass
RESULT S7: pass
RUN test: pass (72 tests); RUN lint: pass; typecheck/e2e not configured
features/test_T042, T038, T041 via unittest: 18 tests OK
SMOKE: not configured
checks.*: all empty, skipped
Repro (local with Base validation, remote without): merge_ticket output starts with `---`, keeps section, prints REFUSED append-only line.
Security (risk serialization, io): no concrete issue in diff; no deserialization or path handling added.
BREAK frontmatter moved under a heading on GitHub: remote moves `## Base validation` above the `---` frontmatter -> merged text starts with the heading, status no longer in frontmatter position -> T048

## Review
- tools/ghproject.py:264 - protected-part placement: fix round 1 replaced a None sentinel that collided with the preamble key; no acceptance test asserts section order (S4 checks presence only)
- tools/ghproject.py:272 - fallback when the remote has no protected unit: local section appended after remote units (A2)
- tools/ghproject.py:219 - `keep_status` insertion position when remote has no status line (builder: least sure)
- tools/ghproject.py:209 - `protected()` must match wflib.sections normalization (date strip, lower) or hooks and merge disagree
- remote unit order is trusted: frontmatter moved under a heading on GitHub stays displaced -> T048
