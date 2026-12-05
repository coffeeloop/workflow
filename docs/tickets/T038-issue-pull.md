---
id: T038
epic: -
status: done
depends_on: [T037]
ui: false
risk: [io, serialization, input]
---
## Goal
`ghproject.py [root] --pull [T<nnn>]` brings ticket edits made on GitHub back into docs/tickets/*.md: each `##` section is merged against the last-synced copy, GitHub wins when both sides changed a section, and the two pipeline-owned parts (`status:` and `## Base validation` TEST SHA/TESTS pairs) can never be changed from GitHub (decision 0004).

## Out of scope
- When pull runs (session start, /ticket, /build, gate.py) and offline fallback wording: T039.
- Creating ticket files from issues that have no local file; issues whose row has no ticket file (goal+link body, no markers).
- docs/decisions/0004 status and README/skill wording: T040.
- Repeated oversize WARN from T037's sync.

## Assumptions
- [x] A1 Scope: pull visits every ticket file whose id has an issue in `.claude/github-project.json` `items`; `--pull T<nnn>` visits only that one. No config or `WF_NO_GITHUB=1` -> nothing happens, exit 0 (same as sync).
- [x] A2 Remote text = `gh issue view <n> --repo <repo> --json body` body, between the first `<!-- workflow:ticket:start -->\n` and the `\n<!-- workflow:ticket:end -->` before the last end marker (T037 A1). Base = the same extraction from the body stored for that id in `.claude/workflow-state/github-sync.json`. Local = the ticket file's bytes decoded as UTF-8 (no newline translation).
- [x] A3 Sections: the preamble (frontmatter + anything before the first `##` heading) is one unit, then one unit per `## ` heading line, fence-aware (wflib heading detection), keyed by heading text plus occurrence number. Each unit's bytes are kept verbatim (CRLF, trailing spaces), so an unchanged section is byte-identical after a pull.
- [x] A4 Per unit, three-way: equal on both sides -> keep; only GitHub changed (remote != base, local == base) -> take remote; only local changed -> keep local; both changed -> remote. Unit added on one side only -> kept; removed on one side whose other side equals base -> removed. Order follows the remote text, local-only units appended in their local order.
- [x] A5 No base (no github-sync entry, or its body has no markers): every unit that differs counts as "both changed", so GitHub wins, except the protected parts in A6/A7.
- [x] A6 `status:` in the preamble is pipeline-owned: the merged preamble always carries the local `status:` line. If the remote `status:` value differs from both base and local (or, with no base, from local), print `REFUSED T<nnn>: status is set by the pipeline, kept <local>` once. Other frontmatter changes follow A4.
- [x] A7 `## Base validation`: if the remote section's ordered TEST SHA/TESTS lines differ from the local ones (any pair edited, removed, reordered or added on GitHub), the local section is kept whole and `REFUSED T<nnn>: ## Base validation TEST SHA/TESTS pairs are append-only, kept local` is printed. Otherwise the section follows A4.
- [x] A8 After merging: if the merged text differs from the local file, it is written as UTF-8 bytes and `PULLED T<nnn>: <comma-separated section names>` is printed (preamble named `frontmatter`). If it differs from the remote text, pull pushes it back with one `gh issue edit <n> --repo <repo> --body <T037 body>`. The pushed (or, when equal, remote) body is stored as that id's `body` in github-sync.json, so the next plain sync makes no issue edit for it.
- [x] A9 Issue body without the markers (old goal+link body, or markers deleted on GitHub): `WARN T<nnn>: issue body has no ticket markers, kept local`, file and issue untouched (the next sync restores the body). Exit 0.
- [x] A10 A `gh` failure for a ticket: `WARN T<nnn>: pull failed: <gh message>`, that file untouched, other tickets still pulled, exit 1 (T039 turns this into its offline warning). Never a partial file write.

## Edge cases
- GitHub-only edit -> S1
- edits in different sections on both sides -> S2
- same section edited on both sides; no last-synced copy -> S3
- GitHub edits TEST SHA/TESTS pairs -> S4
- GitHub edits `status:` -> S5
- `--pull T<nnn>` filter; unknown id -> S6 (unknown id: prints nothing, exit 0)
- nothing changed; CRLF / trailing spaces / no final newline -> S7
- markers missing; gh fails (offline, deleted issue) -> S8
- heading inside a fenced code block -> covered by A3 (wflib fence-aware split), asserted in S2's fixture
- marker line inside the ticket text -> A2 (first start, last end), same as T037
- non-UTF-8 issue body -> out of scope: gh returns JSON strings, always valid Unicode
- concurrent pull and sync -> out of scope: single user; T039 orders the calls
- duplicate `##` headings -> A3 (occurrence number); no separate scenario
- body over 65536 after merge -> push-back uses T037's body builder, which already falls back with its WARN

## Files
budget: 250
- tools/ghproject.py

## Reuse
- tools/wflib.py:44 `heading_mask()` fence-aware heading lines -> use on `splitlines(keepends=True)` lines (rstrip'd for the check) to split byte-exact
- tools/wflib.py:62 `sections()` -> pattern only: rebuilds with `\n`, loses CRLF
- tools/wflib.py:17/:19 `TESTS`/`TEST_SHA` regexes, :196 `test_baselines()` -> use to compare remote vs local pairs
- tools/wflib.py:25 `read()` / :82 `set_field()` -> pattern only (`set_field` writes `\n`; status line must be swapped in place, keeping CRLF)
- tools/ghproject.py:37 `gh()`, :28 `T_START`/`T_END`, :27 `BODY_LIMIT`, :134/:163 github-sync.json load/save -> use
- tools/ghproject.py:84-89 marker body build in `desired()` -> extend: factor out a `ticket_body(text)` used by both sync and pull push-back
- three-way merge / `gh issue view --json body`: none found (only `--json state` at ghproject.py:158) -> new, in ghproject.py
- tests: tests/test_ghproject.py and features/test_T037_issue_full_body.py fake-gh stub -> pattern for the acceptance test's stub

## Dependencies
none

## Scenarios
Scenario: S1 A GitHub-only edit lands in the file
  Given ticket T001 synced (github-sync.json holds its body) and its issue body edited on GitHub in `## Goal` only
  When `ghproject.py <root> --pull` runs
  Then the file's `## Goal` is GitHub's text, every other byte of the file is unchanged, stdout has `PULLED T001: goal`, no `gh issue edit` runs, and a following plain sync runs no `gh issue edit` for T001
  Fails if: the file keeps the old Goal, other sections change, the pull pushes an identical body back, or the next sync re-edits the issue

Scenario: S2 Edits to different sections on both sides are both kept
  Given a synced T001 whose ticket has a fenced code block containing a `## not a heading` line, the local file then edits `## Out of scope`, and GitHub edits `## Goal`
  When `--pull` runs
  Then the file has GitHub's Goal and the local Out of scope, the fenced block is untouched, and exactly one `gh issue edit` for T001 carries a body whose ticket text equals the merged file
  Fails if: either side's edit is lost, the fenced line is treated as a section, or the merged text is not pushed back

Scenario: S3 GitHub wins a section both sides changed, and when there is no last-synced copy
  Given T001 with `## Goal` edited both locally and on GitHub, and T003 with no github-sync.json entry whose GitHub body differs from the local file in `## Assumptions`
  When `--pull` runs
  Then T001's Goal is GitHub's text and T003's Assumptions are GitHub's text
  Fails if: the local version wins either conflict

Scenario: S4 GitHub cannot change Base validation TEST SHA/TESTS pairs
  Given a synced T001 whose GitHub body changes a `TEST SHA:` line in `## Base validation` and also edits `## Goal`
  When `--pull` runs
  Then stdout has `REFUSED T001: ## Base validation TEST SHA/TESTS pairs are append-only, kept local`, the file's Base validation section is byte-identical to before, the file has GitHub's Goal, and one `gh issue edit` pushes a body holding the local TEST SHA line
  Fails if: the edited TEST SHA reaches the file, no REFUSED line is printed, the Goal edit is dropped, or the local value is not pushed back

Scenario: S5 GitHub cannot change status
  Given a synced T001 with local `status: ready` whose GitHub body changes it to `status: done` and adds `risk: [io]`
  When `--pull` runs
  Then stdout has `REFUSED T001: status is set by the pipeline, kept ready`, the file has `status: ready` and GitHub's `risk: [io]`, and one `gh issue edit` pushes a body with `status: ready`
  Fails if: the file's status becomes done, the risk edit is dropped, no REFUSED line, or no push-back

Scenario: S6 `--pull T<nnn>` pulls only that ticket
  Given synced T001 and T003, both edited on GitHub
  When `--pull T003` runs, then `--pull T999` runs
  Then only T003's file changes and gh is only called for T003's issue; the T999 run calls no gh, prints nothing and exits 0
  Fails if: T001 changes or its issue is read, or an unknown id errors

Scenario: S7 Nothing changed leaves bytes alone, CRLF survives a pull
  Given T001 with CRLF line endings, trailing spaces and no final newline, synced; T003 the same but GitHub edits its `## Goal` (keeping CRLF)
  When `--pull` runs
  Then T001's file bytes and mtime are unchanged with no PULLED line and no `gh issue edit`; T003's file equals its old bytes with only the Goal section's bytes replaced, every `\r\n` kept and no final newline added
  Fails if: an unchanged file is rewritten, CRLF becomes LF, trailing spaces are stripped, or a newline is added

Scenario: S8 Unreadable issue leaves the file alone
  Given T001's issue body has no ticket markers, and T003's `gh issue view` exits non-zero
  When `--pull` runs
  Then stdout has `WARN T001: issue body has no ticket markers, kept local` and `WARN T003: pull failed: <gh message>`, both files are byte-identical, no `gh issue edit` runs, and the exit code is 1
  Fails if: a file is changed or emptied, a body is pushed, a WARN line is missing, or the exit code is 0

## Base validation
TEST SHA: 60a8d8b6718d9786f272d068736a4c16d3cc6547
TESTS: features/test_T038_issue_pull.py
RESULT S1: fail   (base; expected: file keeps the old Goal)
RESULT S2: fail   (base; expected: either side's edit lost, no push-back)
RESULT S3: fail   (base; expected: local version wins the conflict)
RESULT S4: fail   (base; expected: no REFUSED line)
RESULT S5: fail   (base; expected: no REFUSED line)
RESULT S6: fail   (base; expected: T003 not pulled)
RESULT S7: fail   (base; expected: Goal not replaced in T003)
RESULT S8: fail   (base; expected: no WARN lines, exit code 0)

## Build notes
Least sure about:
- tools/ghproject.py:merge_ticket: status/Base validation protection only runs when GitHub's unit differs from local and base; a pipeline-appended local pair with an unchanged remote section is kept by A4, not refused.
- tools/ghproject.py:units: line split on `\n` only so CR stays in each unit; heading_mask strips CR for the check.

## Verify 2026-12-05
RESULT S1: pass
RESULT S2: pass
RESULT S3: pass
RESULT S4: pass
RESULT S5: pass
RESULT S6: pass
RESULT S7: pass
RESULT S8: pass
GUARD: 0 fail, 0 warn
CHANGED: tools/ghproject.py
RUN test: pass
RUN lint: fail
ERROR tools/ghproject.py:218 PLC0206 Extracting value from dictionary without calling `.items()`
ERROR tools/ghproject.py:232 B023 Function definition does not bind loop variable `ls`
RUN typecheck/e2e: no verb configured
SMOKE: not configured
Checks (sast/boundaries/dupes/mutate): none configured
Security: not reviewed, verify already failed on lint
fix round 1

## Verify 2026-12-05 (round 2)
RESULT S1: pass
RESULT S2: pass
RESULT S3: pass
RESULT S4: pass
RESULT S5: pass
RESULT S6: pass
RESULT S7: pass
RESULT S8: pass
GUARD: 0 fail, 0 warn
CHANGED: tools/ghproject.py
RUN test: pass
RUN lint: pass
RUN typecheck/e2e: no verb configured
SMOKE T038: not configured (exit 2 equivalent; no `smoke:` in harness)
Checks (sast/boundaries/dupes/mutate): none configured
Security: reviewed tools/ghproject.py diff vs checklist; gh called via argv list (no shell), writes only to ticket paths from wf.tickets, no deserialization of untrusted data beyond json. No concrete issue.
BREAK no-final-newline: remote `## A\na` (no trailing \n) + local-only `## B` unit -> heading glued onto previous line (`a## B`), section lost; tools/ghproject.py merge_ticket join -> T041
BREAK status line deleted on GitHub: remote preamble without `status:` -> status line removed from the file, no REFUSED (A6 says merged preamble always carries local status) -> T042
BREAK base validation removed on GitHub: remote lacks `## Base validation` -> section deleted silently, no REFUSED (A7); removal branch skips the pair check -> T043
BREAK base validation heading recased: remote `## Base Validation` with changed TEST SHA/TESTS -> remote pairs accepted; case-sensitive unit keys vs .lower() A7 check -> T044
BREAK base validation absent locally: remote adds `## Base validation` with pairs -> accepted with GitHub pairs instead of refused -> T045

## Review
- tools/ghproject.py:233 - risk input: Base validation protection only checks a remote unit whose key matches; removal, recased heading, or a section added on GitHub bypasses it (T043-T045). Test-lock invariant: fix before T039 wires pull into hooks/gate
- tools/ghproject.py:228 - status protection only substitutes when the remote preamble has a `status:` line; GitHub deleting it drops status from the file (T042)
- tools/ghproject.py:188 - `units()` splits on `\n` only to keep CRLF; joining a remote unit without final newline glues the next heading on (T041)
- tools/ghproject.py:268 - io: whole-file `write_bytes` of merged text (not atomic temp+rename); A10 "never a partial write" holds only for gh failures before the write
- tools/ghproject.py:63 - `ticket_body()` refactor now shared by sync and pull push-back; T037 sync path changed, covered by T037 tests
- tools/ghproject.py:291 - `main()` now exits with pull's code (1 on any gh failure); T039 must treat exit 1 as offline WARN, not a gate failure
