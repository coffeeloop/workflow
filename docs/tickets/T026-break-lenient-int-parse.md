---
id: T026
epic: E00
status: done
depends_on: []
ui: false
risk: [input]     # command-line argument parsing for tools/ledger.py
---
## Goal
`tools/ledger.py --window N` accepts only a plain ASCII positive integer. Python-lenient spellings
(`1_0`, Arabic-Indic digits, `+3`) and abbreviated flags (`--win 3`) stop with a one-line argparse error
before any file is written. Merges backlog rows T026-T028 (BREAK findings from T014).

## Out of scope
- Other tools' argparse parsers (gate.py, guard_diff.py, backlog.py, run_verb.py): no BREAK filed against them.
- An upper bound on N; changing the default window (5); report() itself.

## Assumptions
- [x] A1 "Plain positive integer" means the value matches `[0-9]+` (ASCII digits only) and is >= 1. Leading zeros (`03`) stay valid: still plain digits.
- [x] A2 `+3` is rejected too (backlog called it harmless; one strict rule is simpler than an exception, and no caller passes a sign).
- [x] A3 Surrounding whitespace (`" 3"`) is rejected by the same rule; no separate scenario (same code path as S1).
- [x] A4 Prefix matching is turned off with `ArgumentParser(allow_abbrev=False)`; `--win 3` then fails with argparse's `unrecognized arguments` error, exit 2.
- [x] A5 Rejection contract is T014's: non-zero exit, stderr names the flag, no `Traceback`, neither `docs/ledger.jsonl` nor `docs/RETRO.md` created.
- [x] A6 Valid calls keep working: `--window 3`, `--window=3`, no flag (T014 S5, T006 S7 regression).

## Edge cases
- underscore separator `1_0` -> S1
- non-ASCII digit `٣` -> S2
- sign `+3` -> S3
- abbreviated flag `--win 3` -> S4
- whitespace `" 3"` -> same check as S1 (A3)
- `--window 03` -> valid by A1; regression only, no scenario
- `--window 3` / `--window=3` / none -> covered by T014 S5, T006 S7

## Files
budget: 30
- tools/ledger.py

## Reuse
- tools/ledger.py:399 `positive_int()` -> tighten in place (digit check before int())
- tools/ledger.py:410 `argparse.ArgumentParser()` -> add `allow_abbrev=False`
- features/test_T014_window_arg.py:27 `assert_rejected()` -> same subprocess + assertions style in the new tests
- searched (inline grep, no explore agent: one function): positive_int, ArgumentParser, --window

## Dependencies
none

## Scenarios
Scenario: S1 --window 1_0 is rejected
  Given a repo with docs/tickets and no docs/ledger.jsonl or docs/RETRO.md
  When `ledger.py <root> --window 1_0` runs
  Then it exits non-zero, stderr mentions `--window`, has no `Traceback`, and neither file exists
  Fails if: exit 0 with the value accepted as 10 and files written

Scenario: S2 --window with a non-ASCII digit is rejected
  Given the same repo
  When `ledger.py <root> --window ٣` (Arabic-Indic three) runs
  Then it exits non-zero, stderr mentions `--window`, has no `Traceback`, and neither file exists
  Fails if: exit 0 with the value accepted as 3 and files written

Scenario: S3 --window +3 is rejected
  Given the same repo
  When `ledger.py <root> --window +3` runs
  Then it exits non-zero, stderr mentions `--window`, has no `Traceback`, and neither file exists
  Fails if: exit 0 with the value accepted as 3 and files written

Scenario: S4 an abbreviated --win flag is not taken as --window
  Given the same repo
  When `ledger.py <root> --win 3` runs
  Then it exits non-zero, stderr mentions `--win`, has no `Traceback`, and neither file exists
  Fails if: exit 0 with `--win` prefix-matched to `--window` and files written

## Base validation
TEST SHA: 9a3dc7912ee9f29d9a44e35a7a63c2f0e7898758
TESTS: features/test_T026_lenient_int_parse.py
RESULT S1: fail   (base; expected: exit 0 with the value accepted as 10 and files written)
RESULT S2: fail   (base; expected: exit 0 with the value accepted as 3 and files written)
RESULT S3: fail   (base; expected: exit 0 with the value accepted as 3 and files written)
RESULT S4: fail   (base; expected: exit 0 with --win prefix-matched to --window and files written)

## Build notes
Least sure about:
- tools/ledger.py:399 positive_int: re.fullmatch (not $) so a trailing newline is rejected.

## Verify 2026-12-05
RESULT S1: pass
RESULT S2: pass
RESULT S3: pass
RESULT S4: pass
GUARD: 0 fail, 1 warn
WARN .claude/github-project.json: not in ## Files
RUN test: pass
RUN lint: pass
(typecheck, e2e: no verb configured)
features/ suite (unittest discover -s features): 119 tests OK
SMOKE: not configured (exit 2 acceptable)
checks.*: all empty, none run
Security (risk: input): diff of tools/ledger.py positive_int uses re.fullmatch [0-9]+ before int(); allow_abbrev=False. No concrete issue.
BREAKER: HELD 12, no BREAK lines

## Review
- tools/ledger.py:400 - input parsing (risk: input): `re.fullmatch(r"[0-9]+")` gates int(); fullmatch also rejects a trailing newline. A value over Python's int-digit limit falls through to argparse's generic "invalid positive_int value" error (still names --window, no files written).
- tools/ledger.py:407 - `allow_abbrev=False` also turns off prefix matching for `--ship` (`--sh` now errors); no caller uses an abbreviation.
- .claude/github-project.json - off-plan but expected: rewritten by render_status.py board sync, not by the builder.
