---
id: T057
epic: -
status: done
depends_on: []
ui: false
risk: [input]
---
## Goal
`ghproject.py --pull` reads the root path and the ticket id correctly whatever order they come in: `--pull /some/root` pulls every ticket of /some/root; `--pull --active T1` pulls only T1. Today main() parses by position and silently pulls nothing or the wrong root (tools/ghproject.py main). Absorbs T058.

## Out of scope
- Pull merge logic, sync, `--init` behavior.
- Validating id shape (T049 decided: no `T\d+` check).
- Changing the callers (gate.py, session_start.py, skills): their forms keep working.

## Assumptions
- [x] A1 Each non-flag argument is classified by what it is, not where it sits: an existing directory is the root; anything else is the ticket id. Ticket ids are never directory names in practice, and every existing caller passes a real directory as root.
- [x] A2 No directory argument -> root is the current directory (as today).
- [x] A3 `--active` and an id can be combined: `--active` still skips `done` tickets, the id still limits to one ticket.
- [x] A4 Two or more non-directory arguments (e.g. `--pull T1 T2`, or a mistyped root plus an id) are ambiguous: print one `ERROR args: <reason>` line and exit 2 with no `gh` call. Two directory arguments: same refusal. Silent wrong pulls are what this ticket removes.
- [x] A5 The same parsing applies without `--pull` (sync, `--init`): root is the directory argument; a non-directory argument there is refused the same way (exit 2) instead of being used as a missing root.
- [x] A6 Existing forms keep working unchanged: `<root> --pull <id>`, `<root> --pull`, `<root> --pull --active`, `--pull <id>` from the repo dir, `<root>` (sync), `--init` (covered by T049 S3 and existing tests).

## Edge cases
- root after `--pull` -> S1
- flag between `--pull` and id -> S2
- id before root / root last -> S3
- two non-directory args (ambiguous, typo'd root) -> S4
- non-directory root on sync (no `--pull`) -> S4
- empty args / no id -> existing behavior, T049 S3
- unknown id -> existing T049 S4
- id that happens to equal a directory name in cwd -> ruled out: ids are `T<nnn>`-style, no such dirs in a repo root; documented in A1

## Files
budget: 40
- tools/ghproject.py

## Reuse
- tools/ghproject.py:301 `pull(root, only, active)` -> use unchanged; only main()'s argument parsing changes
- features/test_T049_pull_by_id.py `Base` (fake gh, sync, pull helper) -> pattern for the new tests
- none found for a shared CLI arg parser in tools/wflib.py (searched: argv, parse_args, argparse)

## Dependencies
none

## Scenarios
Scenario: S1 root after --pull pulls that root
  Given a synced repo at <root> with tickets T001 and T002, and the command run from another directory
  When `ghproject.py --pull <root>` runs
  Then the issues of both T001 and T002 are viewed and the exit code is 0
  Fails if: <root> is taken as the ticket id and nothing (or the cwd's tickets) is pulled

Scenario: S2 flag between --pull and the id
  Given a synced repo with ready tickets T001 and T002, run from the repo dir
  When `ghproject.py --pull --active T001` runs
  Then only T001's issue is viewed and the exit code is 0
  Fails if: T001 is taken as the root, or every ticket is pulled

Scenario: S3 id before root, root last
  Given a synced repo at <root> with tickets T001 and T002, run from another directory
  When `ghproject.py --pull T002 <root>` runs, and separately `ghproject.py --pull --active T002 <root>`
  Then each run views only T002's issue and exits 0
  Fails if: <root> is ignored, T002 is taken as the root, or the wrong set of tickets is pulled

Scenario: S4 ambiguous arguments are refused
  Given a synced repo, run from the repo dir
  When `ghproject.py --pull T001 T002` runs, and separately `ghproject.py /no/such/dir` (sync)
  Then each prints a line starting `ERROR args:`, exits 2, and makes no `gh` call
  Fails if: either exits 0 silently, or calls `gh`

## Base validation
TEST SHA: 83cfa8857a9fd34b5f17c6f555bb434a1c756886
TESTS: features/test_T057_pull_arg_order.py
RESULT S1: fail   (base; expected: <root> taken as ticket id, nothing/cwd tickets pulled)
RESULT S2: fail   (base; expected: T001 taken as root, or every ticket pulled)
RESULT S3: fail   (base; expected: <root> ignored / T002 taken as root / wrong set pulled)
RESULT S4: fail   (base; expected: exits 0 silently instead of exit 2 with ERROR args:)

## Build notes
Least sure about:
- tools/ghproject.py:349 main(): ids that equal an existing dir name in cwd are treated as root (A1).

## Verify 2026-12-05
RESULT S1: pass
RESULT S2: pass
RESULT S3: pass
RESULT S4: pass
GUARD: 0 fail, 0 warn
RUN test: pass (72 tests, tests/)
features: 176 tests OK (unittest discover -s features)
lint: uvx ruff check . -> All checks passed
SMOKE: not configured (exit fine)
checks.*: all empty, skipped
Security (risk: input): no concrete issue; args classified by Path.is_dir, ambiguity refused before any gh call.
BREAK empty-string arg: `--pull ""` is taken as root (Path("").is_dir() is True) and pulls every ticket -> T060
BREAK `--pull=T001` equals form dropped as an unknown flag, plain sync runs (pre-existing) -> T061

## Review
- tools/ghproject.py:351 - risk input: args sorted by Path.is_dir(); "" counts as a dir (-> T060)
- tools/ghproject.py:354 - new exit-2 refusal; callers gate.py:124 and session_start.py pass `<root> --pull [<id>|--active]`, both still one dir + at most one id
- tools/ghproject.py:360 - `--pull=<id>` form still falls through to sync (-> T061)
