---
id: T013
epic: E00
status: done
depends_on: []
ui: false
risk: [input]     # ticket markdown is parsed into sections that gates and the test lock read
---
## Goal
A `## ` line inside a fenced code block is text, not a heading. `rotate_verify` never cuts a fence in half,
`sections()` never opens a phantom section from fenced text, and `append_section()` never treats a fenced line as the
target heading or as the end of that section.

## Out of scope
- Other line scanners that ignore fences (`parse()` reading `Scenario:`/`RESULT` lines, `TESTS`/`TEST SHA` regexes
  inside a section): separate behavior, not heading detection.
- Indented (4-space) code blocks, HTML blocks, `#`/`###` headings.

## Assumptions
- [x] A1 Fence rules follow CommonMark: an opening line is up to 3 spaces of indent and then 3 or more backticks or
  tildes. A backtick fence's info string has no backtick. The fence closes on a line with the same character, at least
  as many of them, and nothing but whitespace after.
- [x] A2 An unclosed fence runs to the end of the file, so no later `## ` line counts as a heading. The worst case is
  that fewer Verify rounds rotate. Nothing gets cut.
- [x] A3 One shared helper in tools/wflib.py marks which lines are headings. All three functions use it. Output for
  tickets without fences does not change.
- [x] A4 The fence line and its content stay in whichever section holds the fence. A fence inside an old Verify round
  moves to the log whole, and a fence in the last round stays in the ticket.

## Edge cases
- fenced `## Verify` inside an older round, two real rounds -> S1 (the reported bug)
- fenced `## Verify` inside the last round -> S2
- fenced `## X` under a real section -> S3 (`sections()` has no phantom key and keeps the fenced text)
- `~~~` fence, longer opening fence (```` closed only by ```` or longer) -> S4
- unclosed fence -> S5 (A2)
- `append_section` target heading appearing only inside a fence -> S6
- no fences at all -> covered by the existing T005 and tests/ suites (A3, unchanged output)
- inline triple backticks mid-line (`` a ```b``` c ``) -> not a fence (A1: must start the line); covered by S4's fixture
- empty / concurrent -> out of scope: pure text functions, single writer

## Files
budget: 120
- tools/wflib.py (`sections`, `rotate_verify`, `append_section`, new heading helper)

## Reuse
- tools/wflib.py:41 `sections`, :71 `rotate_verify`, :94 `append_section` -> the three call sites. Each uses
  `startswith("## ")` (or `index(head)`), so it can call a shared per-line heading mask
- no fence handling anywhere in tools/ or hooks/ (searched: "fence", "```", `startswith("## ")`)
- features/test_T005_ticket_log_split.py -> fixture style (tempdir, ticket with V1/V2/V3 rounds) for S1-S2

## Dependencies
none

## Scenarios
Scenario: S1 Fenced Verify heading in an older round stays with that round
  Given a ticket with real rounds `## Verify 2026-12-01` and `## Verify 2026-12-02`, where the first round contains a
    ``` fence whose content includes the lines `## Verify fake` and `## Other fake` (the second one is needed: with
    only the first, base rotates the whole round by accident)
  When wflib.rotate_verify runs
  Then the log gets the whole first round, both fence lines and `## Verify fake` included. The ticket keeps only the
    second round and has an even number of ``` lines.
  Fails if: the fence is split, leaving an odd number of ``` lines in the ticket or the log, or `## Verify fake` is in
    the ticket

Scenario: S2 Fenced Verify heading in the last round is not rotated
  Given a ticket with real rounds 1 and 2, where round 2 contains a fenced `## Verify fake`
  When wflib.rotate_verify runs
  Then only round 1 goes to the log. The ticket still holds round 2 with its whole fence.
  Fails if: round 2's text before the fence, or the fence itself, goes to the log

Scenario: S3 sections() ignores headings inside a fence
  Given a body with `## Goal`, then a ``` fence containing `## Verify` and `## Files`, then `## Scenarios`
  When wflib.sections parses it
  Then the keys are exactly goal and scenarios. The goal text contains the fenced `## Verify` and `## Files` lines.
  Fails if: `verify` or `files` appears as a key

Scenario: S4 Tilde and longer fences close only on a matching fence
  Given a body with `## A`, then a `~~~` fence holding a `## T` line and closed by `~~~`, then a ```` fence holding a
    ``` line and a `## U` line and closed by ````, then a line `x ```y``` z`, then `## B`
  When wflib.sections parses it
  Then the keys are exactly a and b
  Fails if: `t` or `u` appears as a key (the ```` fence closed early, or tilde fences are ignored), or `b` is missing
    because the inline ``` line opened a fence

Scenario: S5 Unclosed fence hides later headings
  Given a body with `## A`, then a line ``` that is never closed, then `## B`
  When wflib.sections parses it
  Then the only key is a
  Fails if: `b` appears as a key

Scenario: S6 append_section skips a fenced copy of the target heading
  Given a ticket whose `## Notes` section holds a fence with the line `## Blocked`, and which has no real
    `## Blocked` heading
  When wflib.append_section(path, "Blocked", "X") runs
  Then a real `## Blocked` section holding `X` is added at the end of the file and the fence is unchanged
  Fails if: `X` is inserted inside or right after the fenced line

## Base validation
TEST SHA: f66b278
TESTS: features/test_T013_fenced_heading.py
RESULT S1: fail   (base; expected: fence split, odd ``` count / fake heading left in ticket)
RESULT S2: fail   (base; expected: round 2 text before the fence goes to the log)
RESULT S3: fail   (base; expected: verify/files appear as keys)
RESULT S4: fail   (base; expected: t/u appear as keys)
RESULT S5: fail   (base; expected: b appears as a key)
RESULT S6: fail   (base; expected: X inserted inside/after the fenced line)

## Build notes
Least sure about:
- tools/wflib.py:41 `heading_mask`: backtick-fence info-string rule and closing-fence regex
- tools/wflib.py:122 `append_section`: exact-match head now restricted to unfenced lines

## Verify 2026-12-05
GUARD: 0 fail, 0 warn
CHANGED: tools/wflib.py
RESULT S1: pass
RESULT S2: pass
RESULT S3: pass
RESULT S4: pass
RESULT S5: pass
RESULT S6: pass
RUN test: pass (71 tests OK; log .claude/workflow-state/logs/T013-test.log)
RUN lint: pass (log .claude/workflow-state/logs/T013-lint.log)
SMOKE: not configured (exit 0, fine)
CHECKS: sast, boundaries, dupes, mutate all empty in harness; skipped
SECURITY (risk: input): no issue on changed lines; FENCE regex is linear, no path/shell/deserialization use
BREAK append_section onto file ending in unclosed fence: the new section lands inside the open fence, invisible to sections() -> T025
HELD 9 (CRLF, closer with trailing spaces/info string, shorter closer, 4-space indent, backtick in info string, append_section variants)

## Review
- tools/wflib.py:41 - `FENCE`/`heading_mask` now decides every section boundary that gates and the test lock read (`sections()` feeds post_tool.py, gate.py and guard_diff.py), so a wrong fence rule changes what those see
- tools/wflib.py:98 - rotate_verify's `## end` sentinel is masked out after an unclosed fence, so the last Verify span never closes and fewer rounds rotate (A2: safe, untested)
- tools/wflib.py:122 - append_section on a file ending in an open fence writes the new section inside the fence -> T025
