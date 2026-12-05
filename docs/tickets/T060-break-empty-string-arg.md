---
id: T060
epic: -
status: done
depends_on: []
ui: false
risk: [input]
---
## Goal
`ghproject.py` refuses a blank argument instead of reading it as the current directory: `--pull ""` and sync `ghproject.py ""` today pull or sync every ticket of the cwd silently and exit 0, because `Path("").is_dir()` is True (tools/ghproject.py main). BREAK from T057.

## Out of scope
- `--pull=T001` equals form (T061).
- Validating id shape (T049 decided: no `T\d+` check); unknown non-blank ids keep today's behavior.
- pull/sync/init logic and the callers.

## Assumptions
- [x] A1 A blank argument (empty, or only whitespace) is refused, not treated as "no id": a caller that passes `""` almost always meant a variable that came out empty, and pulling everything is the silent wrong result T057 set out to remove.
- [x] A2 Refusal matches T057 A4: one line starting `ERROR args:` on stderr, exit 2, no `gh` call, no file written.
- [x] A3 Applies with and without `--pull` (sync, `--init`), and wherever the blank sits (alone, before or after an id or root).
- [x] A4 Whitespace-only counts as blank: `Path("  ")` is not a directory, so today it becomes the id `"  "`, matches nothing and exits 0 silently, the same failure class.

## Edge cases
- `--pull ""` -> S1
- blank next to a real id or root (`--pull T001 ""`, `--pull "" <root>`) -> S1
- whitespace-only arg -> S1
- sync `ghproject.py ""` -> S2
- `--init ""` -> S2 (same main() path as sync; one case covered there)
- no argument at all -> unchanged, T049/T057 tests
- `--pull=` equals form -> out of scope, T061

## Files
budget: 30
- tools/ghproject.py

## Reuse
- tools/ghproject.py:349 `main()` ambiguous-args refusal (`ERROR args:`, exit 2) -> extend with the blank check
- features/test_T057_pull_arg_order.py fake-gh harness -> pattern for the new tests

## Dependencies
none

## Scenarios
Scenario: S1 blank argument with --pull is refused
  Given a synced repo with tickets T001 and T002, run from the repo dir
  When `ghproject.py --pull ""` runs, and separately `--pull T001 ""`, `--pull "" <root>` and `--pull "  "`
  Then each prints a line starting `ERROR args:` on stderr, exits 2, makes no `gh` call and leaves the ticket files unchanged
  Fails if: any run exits 0, calls `gh`, or pulls a ticket

Scenario: S2 blank argument without --pull is refused
  Given a synced repo, run from the repo dir
  When `ghproject.py ""` (sync) runs, and separately `ghproject.py --init ""`
  Then each prints a line starting `ERROR args:` on stderr, exits 2 and makes no `gh` call
  Fails if: either exits 0, or calls `gh`

## Base validation
TEST SHA: 1fb4a3de2820d09022266b5a9280bd433b4fc460
TESTS: features/test_T060_break_empty_string_arg.py
RESULT S1: fail   (base; expected: any run exits 0, calls gh, or pulls a ticket; observed: `--pull ""` pulls T001+T002, `--pull T001 ""` and `--pull "  "` exit 0; `--pull "" <root>` already exits 2 ERROR args on base)
RESULT S2: fail   (base; expected: either exits 0 or calls gh; observed: `""` and `--init ""` exit 0)

## Build notes
Least sure about:
- tools/ghproject.py:351 blank check runs before dir/id split, so it also rejects blanks with --init/sync.

## Verify 2026-12-05
RESULT S1: pass
RESULT S2: pass
GUARD: 0 fail, 0 warn
CHANGED: tools/ghproject.py
RUN test: pass (72 tests, tests/)
features suite: 193 tests OK
lint (uvx ruff check features/ tools/): All checks passed
SMOKE: not configured (exit 2, fine)
checks.*: all empty in harness, skipped
Security (risk: input): blank-arg check at tools/ghproject.py:351 rejects before use; no issues. NOTE: none.
BREAK zero-width space arg: `--pull $'​'` -> refused as blank vs actual silent exit 0 (str.strip() keeps U+200B) -> T064

## Review
- tools/ghproject.py:351 - blank check uses str.strip(): covers ASCII and Unicode whitespace (NBSP, tab, newline held under breaker), not zero-width chars (T064)
- tools/ghproject.py:350 - check runs only on non-flag args; `--active ''`-style blanks pass through as a separate positional and are caught (breaker held)
