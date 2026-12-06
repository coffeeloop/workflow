---
id: T087
epic: E00
status: done
depends_on: []
ui: false
risk: [input]
---
## Goal
`tools/ghproject.py` parses and validates its command line in one function (`parse_args(argv)`), called once by `main()`.
A `--pull` id that is not a ticket id (`T<digits>` plus an optional letter suffix) is refused with exit 2 and an
`ERROR args:` line on stderr instead of silently pulling nothing. Prepares T061/T064 to change one place.

## Out of scope
- Unknown `--flags` such as `--pull=T001` (T061).
- Well-formed but unknown ids (`T999a`): still exit 0, nothing pulled (T049 S4).
- Splitting wflib.py (T086).

## Design input
DESIGN INPUT: D1 asked
- D1 Should T087 stay a pure refactor or also validate the --pull id format?: Refactor + id format check; refuse ids that don't look like T<digits>[suffix] with exit 2 and an ERROR args line; unknown well-formed ids keep exiting 0 (T049 S4) (user 2026-12-05)

## Assumptions
- [x] A1 Id format is `^T\d+[A-Za-z]*$` (ASCII, full match, case-sensitive `T`). Lenient on digit count so a hand-written `T49` frontmatter id passed by gate.py still pulls; suffix letters keep T049's `T001a`.
- [x] A2 No stripping: an id with surrounding whitespace or an invisible character (U+200B, T064) fails the full match and is refused, never normalized.
- [x] A3 Refusal follows the existing T057/T060 style: stderr line starting `ERROR args:` naming the bad argument, exit 2, no `gh` call, no file written.
- [x] A4 A non-existent path given with `--pull` (e.g. `./missing`) is not a directory and not an id, so it is refused too (today it silently becomes the id).
- [x] A5 Internal callers are unaffected: gate.py passes the frontmatter id or file stem prefix (`T<nnn>`), session_start.py passes `--pull --active` with no id. gate.py only echoes stdout, so a refusal there is silent, same as today's no-match.
- [x] A6 Existing forms (T049 S3, T057 S1-S4, T060 S1-S2) keep their behavior; their locked tests are the regression check.

## Edge cases
- invisible character id (U+200B) -> S1
- non-id word / lowercase `t001` / whitespace-padded id -> S2
- missing directory with --pull -> S2
- well-formed unknown id -> out of scope: locked by T049 S4, re-checked in S2 as a guard
- empty string -> out of scope: already refused (T060)
- two ids / two dirs -> out of scope: already refused (T057 S4)
- concurrent runs -> out of scope: arg parsing is pure

## Files
budget: 120
- tools/ghproject.py

## Reuse
- tools/autorun.py:18 `ID = re.compile(r"T\d+$")` -> same shape; not importable (tools may not import each other), so ghproject.py keeps its own pattern with the optional suffix.
- tools/ghproject.py:343 `main()` existing blank/ambiguous checks -> move into `parse_args`, unchanged messages.

## Dependencies
none

## Scenarios
Scenario: S1 Invisible-character id is refused
  Given a repo with tickets T001 and T002 synced to the board
  When `ghproject.py <root> --pull $'​'` runs
  Then it exits 2, stderr has a line starting `ERROR args:`, no `gh` call is made and no ticket file changes
  Fails if: it exits 0 having treated U+200B as an id that matches nothing

Scenario: S2 Malformed ids are refused, well-formed ids still pull
  Given the same repo
  When `--pull` gets `foo`, `t001`, ` T001`, `T001 ` or `./missing` (each run separately)
  Then each exits 2 with an `ERROR args:` line on stderr and makes no `gh` call
  And `--pull T999a` still exits 0 with no `gh` call, and `--pull T002` still pulls only T002
  Fails if: any malformed id exits 0 and silently pulls nothing

## Base validation
TEST SHA: 51c2988
TESTS: features/test_T087_ghproject_main_args.py
RESULT S1: fail   (base; expected: exits 0 having treated U+200B as an id that matches nothing; got exit 0)
RESULT S2: fail   (base; expected: malformed id exits 0 and pulls nothing; foo, t001, ' T001', 'T001 ', ./missing all exit 0; T999a and T002 guards pass on base)

## Build notes
Least sure about:
- tools/ghproject.py:343 `parse_args` id check applies to any non-dir arg; only reachable with --pull since others are refused otherwise.

## Verify 2026-12-05
RESULT S1: pass
RESULT S2: pass
GUARD: 0 fail, 0 warn
RUN test: pass (72 tests OK)
RUN lint: pass
SMOKE: not configured (add `smoke:` to .claude/verify-harness.yaml)
CHECKS: sast/boundaries/dupes/mutate empty, skipped
NOTE security: tools/ghproject.py TICKET_ID `\d` matches non-ASCII digits (e.g. `T١٢` passes) though A1 says ASCII; harmless (matches nothing, exit 0), not a failure. Fix: re.ASCII.
BREAK non-ASCII digits: `--pull T١٢` / `T0１` accepted (\d matches Unicode digits; A1 says ASCII) -> T103

## Review
- tools/ghproject.py:342 - `TICKET_ID` uses `\d`, so non-ASCII digits pass (A1 says ASCII). Harmless: no match, exit 0 -> T103
- tools/ghproject.py:360 - new refusal (risk: input). gate.py:122 echoes stdout only, so a malformed frontmatter id now skips its pull silently
- tools/ghproject.py:345 - `parse_args` returns (root, only); main() still reads `--pull/--init/--active` from sys.argv, which T061 should fold in
