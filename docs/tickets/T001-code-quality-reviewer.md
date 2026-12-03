---
id: T001
epic: E00
status: done
ui: false
depends_on: []
risk: [input]     # parses agent replies
---
## Goal
After the verifier passes, /build fans out to review agents in parallel instead of running the breaker alone.
This ticket adds the plumbing (select reviewers, merge/dedupe/rank findings, validate P1s, gate on them) and the
first new reviewer, `quality-reviewer`, built on Anthropic's code-review method. Later tickets add one reviewer each.

## Out of scope
- The other 9 reviewers (UI design, UX, security, a11y, performance, data, API contract, test quality).
- Conditional (glob-routed) reviewers: the registry supports a `when` glob list, but nothing uses one yet.
- Posting review comments to GitHub PRs.
- Changing the verifier or what the breaker probes.

## Assumptions
- [x] A1 Order: verifier stays a sequential pass/fail gate; then all selected reviewers run in parallel (one message, fresh context each). The breaker joins the fan-out unchanged (same prompt, same BREAK/HELD/OUT reply).
- [x] A2 Reviewer reply contract: zero or more `FINDING P<1|2|3> <path>:<line> <text>` lines, then a last line `REVIEWED <name>: <n> findings`. The breaker keeps its own format: `BREAK ...` = confirmed P1 (probe evidence), `HELD <n>` = done marker, `OUT ...` = ignored. Strict parsing (revised after 3 breaker rounds): a line whose first word, after stripping markdown decoration (`-*>#`_` and spaces) and a trailing colon, is `finding` or `break` in any case, but which doesn't match the exact format, is `MALFORMED <name>: <line>` and fails the review. Other prose lines are still ignored. A reply file that can't be decoded as UTF-8 is `MALFORMED <name>: unreadable`, never a traceback.
- [x] A3 Only P1 blocks. P1 = must fix, sends the build back to the builder as a fix round (counts toward `max_fix_rounds`). P2/P3 are recorded under `## Verify` and fed into the `## Review` look list; they never block.
- [x] A4 Every non-breaker P1 is checked by a separate `finding-validator` agent (one per P1, in parallel) before it counts. Replies: `CONFIRMED <path>:<line>` or `REJECTED <path>:<line> <reason>`. A rejected P1 is dropped; P2/P3 are not validated.
- [x] A5 The orchestrator writes each agent reply verbatim to `.claude/workflow-state/reviews/<id>/<agent>.txt` (validator replies appended to `validations.txt`) and runs `tools/reviews.py`; it never filters findings itself.
- [x] A6 Dedupe key is `<path>:<line>`. Same key from several reviewers -> one line, highest priority wins, all reviewer names listed. BREAK lines have no file:line and are never deduped.
- [x] A7 The done gate now requires `REVIEW <id>: pass` with the ticket's own id (another id doesn't count) in the latest `## Verify`. Tickets verified before this version need one re-verify (acceptable: no in-flight tickets).
- [x] A8 `quality-reviewer` (Sonnet, effort medium) scope: project-rule compliance (CLAUDE.md / docs/architecture.md, quoting the exact rule), DRY: ignored `## Reuse` entries, new code duplicating an existing helper, and repeated logic within the diff itself (copy-pasted blocks that should be one function), mismatch with the surrounding code's patterns, dead/unused code added by the diff, swallowed errors / silent fallbacks, unrequested scope beyond the ticket. Not in scope (owned elsewhere): functional bugs (verifier/breaker), security, lint/format, pre-existing issues, style nitpicks.
- [x] A9 `quality-reviewer` method taken from Anthropic's `code-review` command and `pr-review-toolkit` `code-reviewer` agent: 0-100 confidence, report only >= 80, their false-positive list (pre-existing, linter-catchable, pedantic, explicitly silenced, looks-wrong-but-correct), diff-only scope. Priority: P1 = quoted rule violation, or ignored `## Reuse` / duplicated existing helper; P2 also covers duplication within the diff; P2 = pattern mismatch, swallowed error, dead code; P3 = minor. Source files: `~/.claude/plugins/marketplaces/claude-plugins-official/plugins/{code-review/commands/code-review.md,pr-review-toolkit/agents/code-reviewer.md}` (adapt, don't copy verbatim; keep the agent under ~40 lines).
- [x] A10 `finding-validator` (Sonnet) gets one finding plus the ticket path, reads only the cited code and rule, and must reply CONFIRMED only when it can point to the exact line and rule/helper; when unsure, REJECTED.
- [x] A11 Version bump to 0.10.0; README map + /build step text updated. Agent prompt quality is not unit-tested; it is checked by the first real /build run (this ticket's own review step uses the new pipeline only after it ships).

## Edge cases
- no changed files -> S1 (no reviewers, pass)
- same file:line from two reviewers -> S2
- P1 not yet validated / validation for an unknown key -> S3
- breaker BREAK without file:line -> S4
- a selected reviewer's reply missing, or missing its `REVIEWED`/`HELD` terminator -> S5
- malformed FINDING (bad priority, no `:line`) -> S5
- FINDING/BREAK written with a colon, bullet, bold or other case; undecodable reply bytes; another ticket's REVIEW line -> S8
- finding text containing "make sure"/"verify that" tripping the gate's CHECK rule -> S6
- concurrent writes to the reviews dir -> out of scope: the orchestrator writes each file after its agent returns
- unauthorized -> out of scope: local CLI, no auth surface

## Files
budget: 400
- tools/reviews.py (new)
- tools/gate.py
- tools/ledger.py
- agents/quality-reviewer.md (new)
- agents/finding-validator.md (new)
- skills/build/SKILL.md
- README.md
- .claude-plugin/plugin.json

## Reuse
- tools/wflib.py `parse()`, `sections()`, `harness()`, `state_dir()` -> use for ticket id, Verify section, state dir
- tools/gate.py:43 `last_section()` -> reuse for latest `## Verify`; `QUIET` regex -> extend for `FINDING P2|P3`, `REVIEW ...: pass`, `REVIEWED`
- tools/ledger.py:34 `STEP_OF_AGENT`, :116 `agent_result()` -> extend, don't fork
- skills/build/SKILL.md step 4 (breaker) -> becomes the fan-out step

## Dependencies
none

## Scenarios
Scenario: S1 Select the always-on reviewers
  Given a ticket and a non-empty list of changed files
  When `reviews.py select <ticket> --changed <files>` runs
  Then it prints `REVIEWERS <id>: breaker quality-reviewer` and exits 0
  And with no changed files it prints `REVIEWERS <id>: none`
  Fails if: a reviewer is missing from the list, or reviewers are selected when nothing changed

Scenario: S2 Merge ranks and dedupes findings
  Given reply files where quality-reviewer reports `P2 a.py:10` and `P3 b.py:5`, and another reviewer reports `P1 a.py:10` (already CONFIRMED)
  When `reviews.py merge <ticket> <dir> --expect <reviewers>` runs
  Then output lists one line for `a.py:10` as P1 naming both reviewers, then `b.py:5` as P3, in P1 -> P3 order
  Fails if: a.py:10 appears twice, keeps the lower priority, drops a reviewer name, or order isn't by priority

Scenario: S3 P1 needs validation before it blocks
  Given quality-reviewer reports `FINDING P1 a.py:10 ...`
  When merge runs with no validations -> it prints `VALIDATE P1 a.py:10 ...`, `REVIEW <id>: validate`, exits 2
  When `validations.txt` has `CONFIRMED a.py:10` -> `FINDING P1 a.py:10 ...`, `REVIEW <id>: fail`, exits 1
  When it has `REJECTED a.py:10 <reason>` -> the P1 is gone, `REVIEW <id>: pass`, exits 0
  And a CONFIRMED/REJECTED line for a key no reviewer reported changes nothing
  Fails if: an unvalidated or rejected P1 fails the review, or a confirmed one passes

Scenario: S4 Breaker BREAK lines are confirmed P1s
  Given the breaker reply has one `BREAK empty name: "" -> error vs crash` line and `HELD 3`
  When merge runs
  Then it prints a P1 line naming the breaker with the BREAK text and `REVIEW <id>: fail`, without asking for validation
  And a breaker reply with only `OUT ...` and `HELD 2` lines adds no finding
  Fails if: BREAK needs validation, is dropped, or OUT counts as a finding

Scenario: S5 Missing or malformed output never passes silently
  Given `--expect breaker quality-reviewer` and no quality-reviewer.txt, or one without a `REVIEWED` line, or one with `FINDING P7 a.py ...`
  When merge runs
  Then it prints `MISSING quality-reviewer` or `MALFORMED quality-reviewer: <line>` and `REVIEW <id>: fail`, exits 1
  Fails if: any of these yields `REVIEW <id>: pass`

Scenario: S6 Done gate enforces the review
  Given a ticket whose latest `## Verify` passes every existing gate check
  When gate.py runs
  Then it refuses (REASON) when there is no `REVIEW <id>: pass` line, or when a `FINDING P1` line is present
  And `FINDING P2 a.py:1 (quality-reviewer) make sure the helper is reused` lines plus `REVIEW <id>: pass` give `GATE <id>: pass`
  Fails if: a ticket without a passing review, or with a P1, gets `GATE pass`; or a P2/P3 line trips the gate

Scenario: S7 Ledger counts review agents
  Given transcripts with `quality-reviewer` and `finding-validator` subagent calls for T001
  When the ledger scans them
  Then those calls are attributed to step `review`, and a `REVIEWED quality-reviewer: 2 findings` reply records result `review`
  Fails if: they land in another step or are dropped from the ticket's totals

Scenario: S8 Strict parsing and own-id gate
  Given a quality-reviewer reply with `- FINDING P1 a.py:1 x`, or `**FINDING P1 a.py:1 x**`, or `finding P1 a.py:1 x`, plus `REVIEWED quality-reviewer: 0 findings`
  Or a breaker reply with `BREAK: empty -> x vs y` or `Break empty` plus `HELD 1`
  Or a quality-reviewer.txt containing the bytes `\xff\xfe`
  When merge runs
  Then each case prints a `MALFORMED <name>: ` line and `REVIEW <id>: fail`, exits 1, with no traceback
  And a prose line such as `This could break callers.` in a reply is ignored (no MALFORMED)
  And gate.py on T001 refuses when the only review line is `REVIEW T999: pass`
  Fails if: any variant yields REVIEW pass, the tool crashes, prose mentioning "break" fails the review, or another ticket's REVIEW line satisfies the gate

## Base validation
TEST SHA: 4f828e0
Re-baselined 2026-12-02 after the user-approved noqa removal (guard_diff reads only one TEST SHA, so later-added S8 tests can't share the old base): original base 38898d2 (S1-S7); S8 tests added at 83980a0; unused noqa removed at 4f828e0 (no assertion change). test_reviews.py unchanged since 38898d2.
TESTS: tests/test_reviews.py tests/test_reviews_strict.py
RESULT S1: fail   (base; expected: reviewers not selected, tool missing)
RESULT S2: fail   (base; expected: a.py:10 not merged, tool missing)
RESULT S3: fail   (base; expected: no validate/fail/pass handling, tool missing)
RESULT S4: fail   (base; expected: BREAK not turned into P1, tool missing)
RESULT S5: fail   (base; expected: missing/malformed output not reported, tool missing)
RESULT S6: fail   (base; expected: gate passes without REVIEW line / with P1; P2 "make sure" line trips CHECK)
RESULT S7: fail   (base; expected: agents land in step quality-reviewer, not review; no result)
RESULT S8: fail   (HEAD 0275a79; 6 of 8 fail as expected: bullet/bold finding, BREAK: and Break breaker forms yield REVIEW pass, non-UTF8 reply gives UnicodeDecodeError traceback, REVIEW T999: pass satisfies gate; lowercase finding and prose-break tests already pass on HEAD)

## Build notes
Off-plan edits: tests/test_runtime.py (added `REVIEW T001: pass` to the gate fixture; the new done-gate requirement made 4 existing gate tests fail).
Least sure about:
- tools/reviews.py:75 a REJECTED P1 drops only the P1 entries for that key; lower-priority entries from other reviewers on the same key stay.
- tools/gate.py:77 the latest `REVIEW` line must be `pass`; a P1 line anywhere in the latest Verify refuses.
- skills/build/SKILL.md:15 prompt text for the fan-out is untested until the first real /build.

## Verify 2026-12-02
RESULT S1: pass
RESULT S2: pass
RESULT S3: pass
RESULT S4: pass
RESULT S5: pass
RESULT S6: pass
RESULT S7: pass
Evidence: unittest discover tests -> Ran 86 tests, OK; uvx ruff check . -> All checks passed!; no error lines.
Guard: 0 fail, 1 warn. WARN .claude/github-project.json: not in ## Files.
Note: builder edited tests/test_runtime.py (gate fixture + `REVIEW T001: pass`); not flagged by guard, not an acceptance file.
Checks: sast/boundaries/dupes/mutate not configured (empty).
BREAK silent drop of P1: BOM-prefixed or lowercase "finding P1 a.py:10 x" + valid REVIEWED terminator -> expected fail (S5) vs actual REVIEW pass (tools/reviews.py:36-39)
BREAK bare BREAK: breaker reply "BREAK" + HELD 1 -> expected confirmed P1 vs actual ignored (tools/reviews.py:41)
BREAK count unchecked: `REVIEWED <name>: <n> findings` count never compared with parsed FINDING lines, so dropped/truncated findings pass undetected
BREAK path normalization: `./a.py:10` and `a.py:10` not deduped; CONFIRMED a.py:10 doesn't match ./a.py:10 (A6 key is path:line)
HELD 5
fix round 1

Fix round 1: lowercase/BOM FINDING now MALFORMED, bare BREAK counted, REVIEWED count checked, paths normalized.
Least sure about:
- tools/reviews.py:44 count check treats MALFORMED lines as findings in the tally

## Verify 2026-12-02 (after fix round 1)
RESULT S1: pass
RESULT S2: pass
RESULT S3: pass
RESULT S4: pass
RESULT S5: pass
RESULT S6: pass
RESULT S7: pass
Evidence: unittest discover tests -> Ran 86 tests, OK; uvx ruff check . -> All checks passed!; no error lines.
Guard: 0 fail, 1 warn. WARN .claude/github-project.json: not in ## Files.
Checks: sast/boundaries/dupes/mutate not configured (empty), skipped.
OUT empty --expect: merge with no reviewers -> REVIEW pass; ruled out by S1 (no changed files = no reviewers = pass)
BREAK key normalization: `FINDING P1 a.py:010` + `CONFIRMED a.py:10` -> expected confirmed vs actual stays VALIDATE (line number not int-normalized)
BREAK pseudo-key collision: `FINDING P1 break:1 x` (path named "break") -> expected needs validation (A4) vs actual treated as BREAK, fails without validation
BREAK verdict ordering: validations `CONFIRMED a.py:1` then `REJECTED a.py:1 no` -> expected fail-safe (confirmed wins) vs actual last-wins, P1 dropped, REVIEW pass
HELD 6
fix round 2

## Verify 2026-12-02 (after fix round 2)
RESULT S1: pass
RESULT S2: pass
RESULT S3: pass
RESULT S4: pass
RESULT S5: pass
RESULT S6: pass
RESULT S7: pass
Evidence: unittest discover tests -> Ran 86 tests, OK; uvx ruff check . -> All checks passed!; no error lines. No typecheck verb in harness.
Guard: 0 fail, 1 warn. WARN .claude/github-project.json: not in ## Files.
CHANGED: .claude-plugin/plugin.json .claude/github-project.json README.md agents/finding-validator.md agents/quality-reviewer.md skills/build/SKILL.md tools/gate.py tools/ledger.py tools/reviews.py
Checks: sast/boundaries/dupes/mutate not configured (empty), skipped.
BREAK breaker format drift: `BREAK: empty -> x vs y` or `Break empty` + HELD 1 -> expected P1/fail (S5) vs actual REVIEW pass, BREAK ignored (tools/reviews.py:57)
BREAK decorated finding: `- FINDING P1 a.py:1 x` or `**FINDING P1 ...**` + `REVIEWED quality-reviewer: 0 findings` -> expected MALFORMED/fail vs actual pass (reviews.py:53-55)
BREAK non-UTF8 reply: `\xff\xfe` bytes in quality-reviewer.txt -> expected MALFORMED line vs actual UnicodeDecodeError traceback, no REVIEW line; validations.txt BOM drops first verdict (both fail safe)
BREAK gate review id: gate.py:72 accepts `REVIEW \S+: pass` for any id; `REVIEW T999: pass` satisfies T001's gate
HELD 5

[CLARIFICATION RESOLVED 2026-12-02] A2 made strict, A7 own id, S8 added.

## Build notes (revision: strict parsing, own-id gate)
Least sure about:
- tools/reviews.py:51 any line whose first decorated word is `break` in a non-breaker reply, or a prose line starting with "Break", is MALFORMED (per A2).
- tools/reviews.py:46 undecodable reply returns done=True so only `unreadable` is reported, no extra MISSING.
- Lint: RUF100 on locked tests/test_reviews_strict.py:8 (unused noqa) is not fixable by the builder.

[CLARIFICATION RESOLVED 2026-12-02, user approved noqa removal] `uvx ruff check .` fails: RUF100 unused noqa at the S8 test file line 8 (base-validation commit 83980a0). Fix = delete that noqa comment only; no assertion changes. Needs the user's OK to unlock the test.

## Verify 2026-12-02 (after strict-parsing revision)
GUARD FAIL: the S8 acceptance test file changed since 38898d22 (read-only after base validation; commit 4f828e0 dropped unused noqa, claimed user-approved). Verify stopped; tests not run.
WARN .claude/github-project.json: not in ## Files
WARN 440 changed lines in non-test files, budget 400
CHANGED: .claude-plugin/plugin.json .claude/github-project.json README.md agents/finding-validator.md agents/quality-reviewer.md skills/build/SKILL.md tools/gate.py tools/ledger.py tools/reviews.py

## Verify 2026-12-02 (re-baselined lock)
GUARD: 0 fail, 0 warn (CHANGED list empty after re-baseline; changed vs 38898d2: .claude-plugin/plugin.json README.md agents/finding-validator.md agents/quality-reviewer.md skills/build/SKILL.md tools/gate.py tools/ledger.py tools/reviews.py)
RESULT S1: pass
RESULT S2: pass
RESULT S3: pass
RESULT S4: pass
RESULT S5: pass
RESULT S6: pass
RESULT S7: pass
RESULT S8: pass
EVIDENCE tests.test_reviews: Ran 18, OK. Full suite (unittest discover tests): Ran 94, OK. uvx ruff check .: All checks passed. No typecheck configured.
CHECKS sast/boundaries/dupes/mutate: not configured (empty), skipped.
BREAK gate review line: `REVIEW T001: pass-not` -> expected not a pass vs actual accepted (tools/gate.py review regex has no end anchor)
BREAK gate unresolved P1: `- FINDING P1 a.py:1 x` in ## Verify -> expected refused vs actual not matched by `^\s*FINDING P1\b`
BREAK merge reply path is a directory: IsADirectoryError traceback vs expected MALFORMED <name>: unreadable, exit 1
HELD 8
fix round 1 (after strict revision)

## Verify 2026-12-02 (after fix round 3)
RESULT S1: pass
RESULT S2: pass
RESULT S3: pass
RESULT S4: pass
RESULT S5: pass
RESULT S6: pass
RESULT S7: pass
RESULT S8: pass
Evidence: unittest discover tests -> Ran 94 tests, OK; tests.test_reviews + test_reviews_strict -> 26 tests OK; uvx ruff check . -> All checks passed!; no error lines. No typecheck verb in harness.
Guard: 0 fail, 0 warn. CHANGED: tools/gate.py tools/reviews.py
Checks: sast/boundaries/dupes/mutate not configured (empty), skipped.
OUT empty --expect: merge with no reviewers -> pass; S1 rules this in (no changed files = no reviewers = pass)
OUT duplicate REVIEWED terminator: count still matches, P3 non-blocking; outcome correct per A2/A3
HELD 6

## Review
- skills/build/SKILL.md:15 - the fan-out step (parallel spawn, reply files, validator loop) is prompt text with no unit test; first real /build on another repo is its first run
- agents/quality-reviewer.md - new reviewer prompt (A8/A9 scope, >=80 confidence, DRY); judge its findings on the first real ticket
- tools/gate.py:72-77 - done gate now needs `REVIEW <own id>: pass` and refuses any P1 line; every in-flight ticket in other repos needs one re-verify
- tools/reviews.py:44-57 - strict parsing: a reply line starting with "Break"/"Finding" in prose form is MALFORMED and fails the review
- tests/test_runtime.py - off-plan edit: gate fixture gained `REVIEW T001: pass`
- docs/tickets T001 ## Base validation - test lock re-baselined to 4f828e0 (guard_diff supports one TEST SHA)
