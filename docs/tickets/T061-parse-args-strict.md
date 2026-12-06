---
id: T061
epic: E00
status: done
depends_on: []
ui: false
risk: [input]
---
## Goal
`tools/ghproject.py` accepts only the command forms its callers use: `[root]`, `[root] --init`, `[root] --pull [id]`,
`[root] --pull --active` (any argument order). Anything else (unknown flag, `--flag=value`, conflicting or repeated
flags, a ticket id with non-ASCII digits) is refused with exit 2 and an `ERROR args:` line on stderr, before any `gh`
call. `main()` acts on what `parse_args` returns and no longer reads `sys.argv` itself. Absorbs T103.

## Out of scope
- `--help`/usage text (no caller needs it; `-h` is refused like any unknown flag).
- Changing what sync, pull or init do once the arguments are accepted.
- Invisible characters in ids (T064, dropped: covered by T087 S1).

## Design input
DESIGN INPUT: D1, D2 asked
- D1 What happens to known flags in combinations no caller uses (`--active` without `--pull`, `--pull` with `--init`, a repeated flag)?: Refuse all: exit 2 + ERROR args naming the conflict; only the forms callers use are accepted (root, --init, --pull [id], --pull --active) (user 2026-12-06)
- D2 `--pull --active <id>` is locked as accepted by T057 S2/S3; refuse it or accept it?: Accept it; T057 wins, drop it from S4 (user 2026-12-06)

## Assumptions
- [x] A1 Known flags are exactly `--pull`, `--init`, `--active`, case-sensitive. Any other argument starting with `-` (`--dry-run`, `--Pull`, `-p`, `-h`, a bare `--`) is an unknown flag and refused.
- [x] A2 `--pull=T001` (or any `--flag=value`) is refused as an unknown flag, never split into flag + value: today it falls through to a full sync, which writes to GitHub.
- [x] A3 Ids match `T[0-9]+[A-Za-z]*` with ASCII only (`re.ASCII` or `[0-9]`); `T١٢` (Arabic-Indic) and `T0１` (fullwidth) are refused. Suffix letters stay ASCII-only too.
- [x] A4 Per D2, `--pull --active <id>` stays accepted (T057 S2/S3 lock it: pulls that id if it is open).
- [x] A5 Refusal style follows T057/T060/T087: one stderr line starting `ERROR args:` that names the offending argument(s), exit 2, no `gh` call, no file written.
- [x] A6 Callers are unaffected: session_start.py passes `<root> --pull --active`, gate.py passes `<root> --pull <id>`, skills pass `. --pull T<nnn>` and `--init`, render_status.py passes `<root>`. The locked tests of T049, T057, T060 and T087 are the regression check.
- [x] A7 Reuse search done inline (the only parser is `parse_args` in tools/ghproject.py; no subagent needed for a one-function change).

## Edge cases
- `--flag=value` form -> S1
- unknown / wrong-case / single-dash / bare `--` flag -> S2
- non-ASCII digits in id (Arabic-Indic, fullwidth) -> S3
- conflicting or repeated known flags (`--active` alone, `--pull --init`, `--pull --pull`) -> S4; `--pull --active <id>` accepted per D2 (T057 S2/S3)
- valid forms in any order -> out of scope: locked by T057 S1-S4 and T049
- empty string / two ids / invisible character -> out of scope: already refused (T060, T057 S4, T087 S1)
- concurrent runs -> out of scope: argument parsing is pure

## Files
budget: 150
- tools/ghproject.py

## Reuse
- tools/ghproject.py:345 `parse_args(argv)` -> extend; it already owns blank/ambiguous/id checks
- tools/ghproject.py:342 `TICKET_ID` -> tighten to ASCII
- features/test_T087_ghproject_main_args.py fake `gh` + fixture repo -> reuse its pattern for the tests

## Dependencies
none

## Scenarios
Scenario: S1 --pull=T001 is refused, not run as a sync
  Given a repo with a GitHub project config and ticket T001, and a fake `gh` that logs every call
  When `ghproject.py <root> --pull=T001` runs
  Then it exits 2, stderr has an `ERROR args:` line naming `--pull=T001`, and `gh` was never called
  Fails if: it exits 0 or calls `gh` (today it falls through to a full sync)

Scenario: S2 unknown flags are refused
  Given the same repo and fake `gh`
  When `ghproject.py <root>` runs with each of `--dry-run`, `--Pull`, `-p`, `--`
  Then each run exits 2 with an `ERROR args:` line naming that argument, and `gh` was never called
  Fails if: any of them exits 0 or calls `gh` (today `--dry-run`, `--Pull`, `--` run a sync)

Scenario: S3 ids with non-ASCII digits are refused
  Given the same repo and fake `gh`
  When `ghproject.py <root> --pull T١٢` and `ghproject.py <root> --pull T0１` run
  Then each exits 2 with an `ERROR args:` line naming the id, and `gh` was never called
  Fails if: either exits 0 (today `\d` matches Unicode digits)

Scenario: S4 conflicting or repeated known flags are refused
  Given the same repo and fake `gh`
  When `ghproject.py <root>` runs with each of `--active`, `--pull --init`, `--pull --pull`
  Then each run exits 2 with an `ERROR args:` line, and `gh` was never called
  Fails if: any of them exits 0 or calls `gh` (today `--active` syncs, the others pull)

## Clarification
[ANSWERED 2026-12-06: D2, accept `--pull --active <id>`] S4 / A4 vs locked T057 tests
S4 and A4 refuse `--pull --active T001`, but T057 `test_s2_flag_between_pull_and_id` (features/test_T057_pull_arg_order.py:168) and `test_s3_id_before_root_root_last` (:176, `--pull --active T002 <root>`) lock that form as exit 0 (a pull of that id). Both cannot pass. Question: is `--pull --active <id>` refused (then T057 S2/S3 must be updated, they are not in this ticket's Files) or accepted (then drop that case from S4/A4/D1)?
State: parse_args implemented per ticket in tools/ghproject.py (uncommitted); all other tests pass, only those 2 T057 tests fail.

## Base validation
TEST SHA: d4ebbf379bd201ef88d4ab93c99f244cb8b3aff5
TESTS: features/test_T061_parse_args_strict.py
RESULT S1: fail   (base; expected: exits 0 / calls gh, falls through to a full sync)
RESULT S2: fail   (base; expected: --dry-run, --Pull, -- exit 0; -p already refused, as the ticket states)
RESULT S3: fail   (base; expected: both non-ASCII-digit ids exit 0)
RESULT S4: fail   (base; expected: all four forms exit 0)

TEST SHA: 734cfc922f798a4b56ad75198b8cef65c78b0453
TESTS: features/test_T061_parse_args_strict.py
RESULT S1: fail   (base 90e1995; expected: exits 0 / calls gh, falls through to a full sync)
RESULT S2: fail   (base 90e1995; expected: --dry-run, --Pull, -- exit 0)
RESULT S3: fail   (base 90e1995; expected: both non-ASCII-digit ids exit 0)
RESULT S4: fail   (base 90e1995; expected: --active, --pull --init, --pull --pull exit 0)

## Build notes
Least sure about:
- tools/ghproject.py:351 parse_args: `--pull --active <id>` accepted per D2; pull() receives both only and active, check it handles both as T057 expects (T057 S2/S3 pass).

## Verify 2026-12-06
GUARD: 0 fail, 0 warn
CHANGED: tools/ghproject.py
RESULT S1: pass
RESULT S2: pass
RESULT S3: pass
RESULT S4: pass
RUN test: pass
RUN lint: pass
(features/ run via unittest discover -s features: 236 tests OK, includes T061 and T057)
SMOKE T061: not configured (exit 0)
Checks: sast/boundaries/dupes/mutate not configured.
Security (risk: input): no issue. Unknown/prefixed args refused, ids matched with re.ASCII, refusals exit 2 before any gh call.
BREAK: none (breaker held 19 probes)

## Review
- tools/ghproject.py:363 parse_args - any argument starting with `-` is a flag, so a root directory literally named `-x` is now refused as unknown (no caller passes one).
- tools/ghproject.py:351 parse_args - `--pull --active <id>` accepted per D2; pull() gets both only and active (T057 S2/S3 cover it).
- tools/ghproject.py:342 TICKET_ID - `re.ASCII` + `[0-9]` narrows ids; its only use is the --pull id check (:375).
- tools/ghproject.py:380 main - acts on parse_args' mode only; no sys.argv reads left.
