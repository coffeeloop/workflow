---
id: T014
epic: E00
status: done
depends_on: []
ui: false
risk: [input]     # command-line argument parsing for tools/ledger.py
---
## Goal
`tools/ledger.py --window N` accepts only a positive integer, in both `--window N` and `--window=N` form.
Anything else (0, negative, non-integer, missing value) stops with a one-line error before any file is written,
instead of a traceback or a silently wrong report. Merges backlog rows T014-T018.

## Out of scope
- Changing the default window (5) or how the window is computed in `report()`.
- An upper bound on N (a window larger than the done-ticket count already reports "Not enough data").
- T019 (malformed event ts) and other ledger.py rows.

## Assumptions
- [x] A1 Invalid `--window` exits non-zero with a message on stderr naming `--window`; no Python traceback.
- [x] A2 On an invalid `--window`, `docs/ledger.jsonl` and `docs/RETRO.md` are not created or changed (validate before scanning/writing).
- [x] A3 `--window=3` behaves exactly like `--window 3`.
- [x] A4 0 and negative numbers are invalid (N must be >= 1).
- [x] A5 main() moves to `argparse` like gate.py, guard_diff.py, backlog.py, run_verb.py (positional root default `.`, `--ship`, `--window` with a positive-int type). argparse's own exit code 2 and `usage:`/`error:` lines are acceptable.
- [x] A6 Existing calls keep working: no flags, `<root>`, `<root> --ship`, `<root> --window 3` (T006 S7).

## Edge cases
- `--window 0` -> S1
- `--window -2` -> S2
- `--window abc` -> S3
- `--window` with no value (last arg) -> S4
- `--window=3` -> S5
- `--window 2.5` -> S3 (same non-integer path; one case is enough)
- `--window` given twice -> out of scope: argparse takes the last, harmless
- valid `--window 3` and no flag -> covered by T006 S1/S7 regression

## Files
budget: 120
- tools/ledger.py

## Reuse
- tools/gate.py:117, tools/guard_diff.py:134, tools/backlog.py:47, tools/run_verb.py:26 `argparse.ArgumentParser()` -> follow the same pattern in ledger.py main()
- tools/ledger.py:287 `report(root, rows, table, window=5)` -> unchanged; only main() parsing changes
- features/test_T006_retro_prune_flag.py:51 subprocess invocation style -> reuse in the new tests
- searched (inline grep, no explore agent: one function): argparse, sys.exit, window

## Dependencies
none

## Scenarios
Scenario: S1 --window 0 is rejected
  Given a repo with docs/tickets and no docs/ledger.jsonl or docs/RETRO.md
  When `ledger.py <root> --window 0` runs
  Then it exits non-zero, stderr mentions `--window`, has no `Traceback`, and neither file exists
  Fails if: exit 0 with a "Last 0 tickets" report (current: `done[-0:]` selects all tickets)

Scenario: S2 --window -2 is rejected
  Given the same repo
  When `ledger.py <root> --window -2` runs
  Then it exits non-zero, stderr mentions `--window`, has no `Traceback`, and neither file exists
  Fails if: exit 0 with a nonsense window report

Scenario: S3 --window abc is rejected cleanly
  Given the same repo
  When `ledger.py <root> --window abc` runs
  Then it exits non-zero, stderr mentions `--window`, has no `Traceback`, and neither file exists
  Fails if: a ValueError traceback, or ledger.jsonl written before the crash

Scenario: S4 --window with no value is rejected cleanly
  Given the same repo
  When `ledger.py <root> --window` runs (flag last, no value)
  Then it exits non-zero, stderr mentions `--window`, has no `Traceback`, and neither file exists
  Fails if: an IndexError traceback, or ledger.jsonl written before the crash

Scenario: S5 --window=3 overrides the default
  Given a repo with 3 done tickets with runs
  When `ledger.py <root> --window=3` runs
  Then it exits 0 and docs/RETRO.md shows `Last 3 tickets`
  Fails if: the flag is ignored and the report shows `Last 5 tickets` / "Not enough data (3 of 5 ...)"

## Base validation
TEST SHA: 3871f265abda4bba4331738f7e566cfc17f0f5a2
TESTS: features/test_T014_window_arg.py
RESULT S1: fail   (base; exit 0 "Last 0 tickets" report, expected: exit 0 with a "Last 0 tickets" report)
RESULT S2: fail   (base; exit 0, expected: exit 0 with a nonsense window report)
RESULT S3: fail   (base; ValueError traceback, expected: ValueError traceback)
RESULT S4: fail   (base; IndexError traceback, expected: IndexError traceback)
RESULT S5: fail   (base; "--window=3" ignored, report shows "Last 5 tickets", expected: flag ignored, Last 5 tickets)

## Build notes
Least sure about:
- tools/ledger.py:394 positive_int: ValueError mapped to 0 so one error path covers non-integers.

## Verify 2026-12-05
RESULT S1: pass
RESULT S2: pass
RESULT S3: pass
RESULT S4: pass
RESULT S5: pass
GUARD: 0 fail, 0 warn
CHANGED: tools/ledger.py
RUN test: pass (71 tests OK; log .claude/workflow-state/logs/T014-test.log)
RUN lint: pass
SMOKE: not configured (exit 0)
Checks: sast/boundaries/dupes/mutate all empty in harness, skipped.
Security (risk: input): positive_int rejects non-int and <1 via argparse; no path/shell/eval use. No issues.
BREAK lenient int parse: `--window 1_0` -> expected error (not a plain positive integer) vs actual accepted as 10, rc=0, files written -> T026
BREAK lenient int parse: `--window ٣` (Arabic-Indic digit) -> expected error vs actual accepted as 3 (`--window +3` is also accepted; harmless) -> T027
BREAK argparse prefix match: `--win 3` -> expected unknown-arg error vs actual accepted as --window (allow_abbrev default; the fix is `allow_abbrev=False`). Minor. -> T028

## Review
- tools/ledger.py:395 - positive_int maps any int() ValueError to 0 so one error path covers both; int() is lenient (`1_0`, non-ASCII digits) -> T026, T027
- tools/ledger.py:405 - parse_args now rejects unknown args (base ignored them); callers checked: hooks/pre_tool.py:246 and skills ship/retro pass only root/--ship
- tools/ledger.py:405 - argparse allow_abbrev default accepts `--win 3` -> T028
- tools/ledger.py:4 - module usage docstring still lists only `[root] [--ship]`, not `--window N`
