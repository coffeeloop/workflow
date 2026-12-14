---
id: T120
epic: E01
status: done
depends_on: [T119]
ui: false
risk: [io]
---
## Goal
CI runs the done gate: on a pull request, `gate.py --base <PR base sha>` runs gate.py's checks for every ticket the PR
marks `done`, using CI's own verb runs as test evidence, and the `ci` check fails when one of those tickets doesn't pass
its gate. Holds for any host (decision 0008 D1, @E01-S1).

## Out of scope
- The pre-push hook (T121, @E01-S2).
- Running smoke in CI (D2): smoke stays a local-gate check; a CI smoke step would be its own ticket.
- A PR that hand-edits ci.yml (e.g. drops the gate step) without marking any ticket done: the drift check runs per gated ticket only (follow-up).
- Running the gate on `push` to main (the PR run already gated the same content, same as T119 A6).
- Two tickets in one PR false-failing the test lock (T139).

## Design input
DESIGN INPUT: D1, D2 asked
- D1 Where the CI gate gets its test evidence (local run_verb records are gitignored): CI's own verb runs; the gate step runs after the verb steps and accepts CI's records (`ci-<verb>.json`, written at HEAD in the same job) as evidence for every done ticket (user 2026-12-13)
- D2 What the CI gate does when the harness configures `smoke:`: skip smoke in CI, check test verbs + ticket text only, and print one line saying smoke was not checked in CI (user 2026-12-13)

## Assumptions
- [x] A1 CLI: `gate.py --base REF [--root DIR]`, used instead of the ticket path (ticket mode unchanged). Range is `merge-base(REF, HEAD)..HEAD`. Unknown REF or no merge-base -> `REASON <text>`, exit 2 (mirrors guard_diff.py --base, T119 A1).
- [x] A2 "Ticket the PR marks done" = a `docs/tickets/T*.md` file added or modified in the range whose frontmatter status is `done` at HEAD and was not `done` at the merge-base (absent counts as not done). Tickets already done at the merge-base, and tickets not done at HEAD, are not gated. Deleted ticket files are ignored.
- [x] A3 Evidence (D1): for each gate verb the CI mode reads `<logs>/ci-<verb>.json` instead of `T<nnn>-<verb>.json`; result and freshness rules are unchanged (missing -> REASON naming the verb, non-pass -> REASON, stale -> REASON).
- [x] A4 Smoke (D2): with `smoke:` configured, the CI mode doesn't check smoke and prints `SKIP T<nnn>: smoke (local gate only)` for each gated ticket. The "adds index.html but no smoke" check still runs (it reads git, not a record).
- [x] A5 The CI mode never pulls from GitHub (`pull_first` is skipped): the PR's ticket file is the record CI judges, and CI has no gh auth to rely on.
- [x] A6 Output: per gated ticket its `REASON` lines then `GATE T<nnn>: pass|fail`; no ticket marked done in range -> `GATE: none`, exit 0. Exit 1 when any ticket fails. Every other check in `check()` (Verify RESULTs, Review/Verify triage, ui LOOKED, ci.yml drift) runs unchanged.
- [x] A7 ci_gen renders a `gate` step after the verb steps and before the log upload: `if: github.event_name == 'pull_request'`, `run: python3 <tools dir>/gate.py --base ${{ github.event.pull_request.base.sha }}` (same tools dir rule as the test-lock step).
- [x] A8 Vendored mode adds `gate.py` and `ci_gen.py` to the vendor set (gate.py's ci.yml drift check runs ci_gen.py from its own directory; a vendored ci_gen compares the vendor set to itself, so it reports current). Existing vendored repos report `CI vendor: drift` until regenerated (as T119 A7).
- [x] A9 This repo's `.github/workflows/ci.yml` is regenerated and committed so `ci_gen.py --check` stays current.

## Edge cases
- PR marks a ticket done whose gate fails (Verify RESULT fail) -> S1
- PR marks a ticket done, all checks pass, only CI evidence exists (no T<nnn>-test.json) -> S2
- ticket done before the PR, touched by a status note; ticket in the PR still draft/building -> S3
- no ticket marked done -> S3 (`GATE: none`)
- CI evidence missing or failed -> S4
- smoke configured -> S5
- unknown/malformed base ref -> S6
- ci.yml step, PR-only, ordered after verbs; vendored copy -> S7, S8
- two tickets marked done, one failing -> S1 (exit 1 if any fails)
- status flipped to done in a file that existed at the base -> S1 (status at the merge-base decides, A2)
- concurrent PRs -> ruled out: each run is its own checkout

## Files
budget: 200
- tools/gate.py (--base mode, evidence prefix, smoke skip)
- tools/ci_gen.py (gate step, vendor set)
- .github/workflows/ci.yml (regenerated)
- README.md (usage line)

## Reuse
- tools/guard_diff.py:139 `run_base()` merge-base + `git diff --name-only --diff-filter=AM mb..HEAD -- docs/tickets/` -> same pattern (tools may not import each other: copy the few lines)
- tools/wfcore/gitio.py:14 `git_out` -> `git show <mb>:<path>` for the status at the merge-base; frontmatter via `wfcore.ticket.FM`
- tools/gate.py:77 `check(root, ticket)` -> reuse with an evidence-prefix and skip-smoke parameter, not a copy
- tools/ci_gen.py:96 test-lock block -> pattern for the gate step; :114 `vendor_files`, :119 `vendor_state` -> extend
- features/test_T119_ci_test_lock.py `Repo` temp-git fixture; features/test_T118_gate_fresh_untracked.py gate ticket template -> test pattern

## Dependencies
none

## Scenarios
Scenario: S1 A PR that marks a ticket done with a failing gate fails CI @E01-S1
  Given main at commit B holds ticket T900 with `status: building`, and a branch sets T900 to `status: done` with `## Verify` containing `RESULT S1: fail`, and a passing, fresh `ci-test.json` record at HEAD (harness `gate_verbs: [test]`)
  When `python3 tools/gate.py --base B` runs on the branch head
  Then it prints `REASON RESULT S1: fail` and `GATE T900: fail` and exits 1
  Fails if: exit 0, no `GATE T900: fail` line, or `--base` is rejected as an unknown argument

Scenario: S2 A PR that marks a ticket done with a passing gate, judged on CI's evidence, passes
  Given the same branch, with `## Verify` containing only `RESULT S1: pass`, a passing fresh `ci-test.json` record, and no `T900-test.json`
  When `gate.py --base B` runs
  Then it prints `GATE T900: pass` and exits 0
  Fails if: exit non-zero, no `GATE T900: pass` line, or a REASON asks for evidence from `run_verb.py test --ticket T900`

Scenario: S3 Only tickets the PR marks done are gated
  Given main at B holds T800 already `status: done` with `RESULT S1: fail` in its Verify, and the branch edits T800's ticket file and adds T901 with `status: building`
  When `gate.py --base B` runs
  Then it prints `GATE: none`, no `GATE T800` or `GATE T901` line, and exits 0
  Fails if: T800 or T901 is gated, or exit non-zero

Scenario: S4 Missing or failed CI evidence fails the gate
  Given the S2 branch with no `ci-test.json` record (case a), or a `ci-test.json` whose result is `fail` (case b)
  When `gate.py --base B` runs
  Then each case prints a REASON naming the `test` verb and `GATE T900: fail`, and exits 1
  Fails if: either case exits 0

Scenario: S5 Smoke is skipped in CI, said in one line
  Given the S2 branch and a harness with `smoke:` configured (build and preview), and no smoke record
  When `gate.py --base B` runs
  Then it prints `SKIP T900: smoke (local gate only)` and `GATE T900: pass`, and exits 0
  Fails if: a smoke REASON fails the gate, or no `SKIP T900:` line

Scenario: S6 Unknown base ref is a usage error
  Given a branch
  When `gate.py --base nosuchref` runs
  Then it prints a `REASON` line and exits 2
  Fails if: exit 0 or 1, or a Python traceback

Scenario: S7 ci_gen wires the gate into CI after the verbs
  Given a repo harness with verbs `test` and `lint`
  When `ci_gen.py` renders ci.yml
  Then it has a `gate` step with `if: github.event_name == 'pull_request'` and `run: python3 tools/gate.py --base ${{ github.event.pull_request.base.sha }}`, placed after the `lint` step and before the log upload; and this repo's committed ci.yml passes `ci_gen.py --check`
  Fails if: no gate step, it runs on push, it comes before a verb step, or `--check` reports drift on this repo

Scenario: S8 Vendored repos get the gate too
  Given a repo rendered with `ci_gen.py --vendor`
  When ci.yml and `.claude/wf/` are written
  Then the gate step runs `python3 .claude/wf/gate.py --base ...`, `.claude/wf/gate.py` and `.claude/wf/ci_gen.py` exist, and `ci_gen.py --check` reports `CI vendor: current`
  Fails if: the step points at `tools/gate.py`, either file is missing, or `--check` reports vendor drift right after writing

## Build notes
Least sure about:
- tools/gate.py:newly_done (status at merge-base via regex on frontmatter text)
- tools/gate.py:run_base prints SKIP per gated ticket whenever smoke is configured

## Base validation
TEST SHA: a05a1eb
TESTS: features/test_T120_ci_gate.py
RESULT S1: fail   (base; expected: --base rejected as unknown argument)
RESULT S2: fail   (base; expected: --base rejected, no GATE T900: pass line)
RESULT S3: fail   (base; expected: --base rejected, no GATE: none line)
RESULT S4: fail   (base; expected: --base rejected, no REASON/GATE T900: fail)
RESULT S5: fail   (base; expected: --base rejected, no SKIP T900 line)
RESULT S6: fail   (base; expected: exit 2 from argparse but no REASON line)
RESULT S7: fail   (base; expected: no gate step in ci.yml)
RESULT S8: fail   (base; expected: no gate step in vendored ci.yml)

## Verify 2026-12-13
RESULT S1: pass
RESULT S2: pass
RESULT S3: pass
RESULT S4: pass
RESULT S5: pass
RESULT S6: pass
RESULT S7: pass
RESULT S8: pass
GUARD: 0 fail, 0 warn
CHANGED: .github/workflows/ci.yml README.md tools/ci_gen.py tools/gate.py
RUN test: pass
RUN features: pass
RUN lint: pass
SMOKE: not configured (exit 2, fine)
CHECKS: sast/boundaries/dupes/mutate all empty in harness, none run
SECURITY: risk io; diff of gate.py/ci_gen.py read against checklist; git called with arg lists, no shell, no issues
HELD 7 (breaker: missing/stale ci evidence, --base HEAD, done at merge-base, CRLF ticket, unknown ref, quoted status)

## Review
- tools/gate.py:173 - status at the merge-base read by a regex on `git show` frontmatter, while HEAD uses wf.read; the two parsers could disagree on odd frontmatter (quoted value parses as not done on both sides)
- tools/gate.py:159 - `newly_done` decides which tickets CI gates; a ticket edited to done outside docs/tickets/T*.md is never gated
- tools/gate.py:103 - `if ci: pass` skips the smoke record check entirely in CI mode (D2); the index.html-without-smoke check still runs
- tools/ci_gen.py:116 - vendor set now includes gate.py and ci_gen.py; existing vendored repos report `CI vendor: drift` until regenerated
- tools/ci_gen.py:99 - gate step is PR-only and after the verb steps; a PR that drops it from ci.yml without marking a ticket done isn't caught (out of scope)
