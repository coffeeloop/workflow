---
id: T049
epic: -
status: done
depends_on: []
ui: false
risk: [input]
---
## Goal
`ghproject.py [root] --pull <id>` pulls only the named ticket whatever its id looks like (e.g. `T001a`), so gate.py's pull-first never pulls every synced ticket. Also (absorbs T050): the fallback issue body for a backlog row with no ticket file stops saying GitHub edits are "overwritten", in line with decision 0004.

## Out of scope
- Changing how ids are assigned or validated elsewhere (wflib, backlog ROW regex `T\d+`).
- Pull merge logic, sync of ticket bodies, the gate's verdict.
- Other stale wording outside tools/ghproject.py's fallback body (T040 covered the docs).

## Assumptions
- [x] A1 The id is the argument right after `--pull` when it does not start with `--`, matching the documented usage `ghproject.py [root] --pull [T<nnn>]` and the gate/skill calls (`<root> --pull <id>`). Any such token is the id; no `T\d+` shape check. The remaining non-flag argument (if any) is root.
- [x] A2 `--pull` with no id (or followed by a flag like `--active`) still pulls every synced ticket, as today (SessionStart hook relies on it).
- [x] A3 An id that matches no synced ticket pulls nothing: no `gh` call, no file change, exit 0. Safer than falling back to "all".
- [x] A4 The id is matched against each ticket's `id:` frontmatter (falling back to the filename stem), the same key pull() already uses; no new matching rule.
- [x] A5 Fallback body for a row with no ticket file: still regenerated from the backlog row on each sync (that is the current, intended behavior: there is no record yet), so the text says it is generated from docs/backlog.md and that the issue becomes the ticket's record once /ticket writes it. It must not contain "overwritten".
- [x] A6 Ticket-file bodies (`ticket_body`) are unchanged.

## Edge cases
- id with a suffix (`T001a`) -> S1, S2
- normal id (`T002`) still pulls one -> S3
- no id / `--active` after `--pull` -> S3
- unknown id -> S4
- root omitted (`ghproject.py --pull T002` run from the repo dir) -> S3
- id that looks like a path, or empty string -> out of scope: callers always pass root first and a ticket id after `--pull`
- concurrent pulls -> out of scope: unchanged by this ticket

## Files
budget: 60
- tools/ghproject.py

## Reuse
- tools/ghproject.py:316 pull() `only` filter by `meta id` -> keep, only fix how main() fills `only`
- features/test_T039_pull_before_read.py fake `gh` on PATH with FAKE_GH_LOG call log -> reuse the pattern for the tests
- tools/gate.py:120 pull_first() already passes the ticket's real id -> no change

## Dependencies
none

## Scenarios
Scenario: S1 Pull by a non-numeric-suffix id pulls only that ticket
  Given synced tickets T001a and T002, each with a GitHub issue
  When `ghproject.py <root> --pull T001a` runs
  Then only T001a's issue is fetched and only T001a's file can change
  Fails if: T002's issue is also fetched (id dropped, every ticket pulled)

Scenario: S2 Gate on a T001a ticket pulls only that ticket
  Given synced tickets T001a and T002, each with a GitHub issue
  When gate.py runs on T001a's ticket
  Then the pull-first step fetches only T001a's issue
  Fails if: T002's issue is fetched during the gate run

Scenario: S3 Existing pull forms keep working
  Given synced tickets T001a and T002
  When `--pull T002` runs, `--pull` runs with no id, `--pull --active` runs, and `--pull T002` and `--pull T001a` run from inside the repo with root omitted
  Then they fetch T002 only, all, the non-done ones, T002 only, and T001a only, respectively
  Fails if: any form fetches a different set of issues than listed

Scenario: S4 Unknown id pulls nothing
  Given synced tickets T001a and T002
  When `ghproject.py <root> --pull T999a` runs (an id no synced ticket has)
  Then no issue is fetched, no ticket file changes, and the exit code is 0
  Fails if: any issue is fetched or the exit code is non-zero

Scenario: S5 Fallback issue body follows decision 0004
  Given a backlog row with no ticket file and a GitHub board config
  When sync builds that row's issue body
  Then the body names docs/backlog.md as its source and says the issue becomes the ticket's record once the ticket is written, and does not say edits are overwritten
  Fails if: the body contains "overwritten" or lacks the record wording

## Base validation
TEST SHA: 8f19ca7
TESTS: features/test_T049_pull_by_id.py
RESULT S1: fail   (base; expected: T002's issue is also fetched)
RESULT S2: fail   (base; expected: T002's issue is fetched during the gate run)
RESULT S3: fail   (base; expected: a form fetches a different set; root-omitted `--pull T001a` fetches nothing/all)
RESULT S4: fail   (base; expected: issues fetched; test uses unknown id T999a, since T999 already passes on base)
RESULT S5: fail   (base; expected: body contains "overwritten")

## Build notes
Least sure about:
- tools/ghproject.py:351 id is the token right after --pull (any non-flag), root is the remaining arg.

## Verify 2026-12-05
RESULT S1: pass
RESULT S2: pass
RESULT S3: pass
RESULT S4: pass
RESULT S5: pass
GUARD: 0 fail, 0 warn
CHANGED: tools/ghproject.py
RUN test: pass (72 tests OK; features/test_T049_pull_by_id.py 5 OK)
RUN lint: pass (All checks passed!)
RUN typecheck/e2e: not defined in harness
SMOKE: not configured (add `smoke:` to .claude/verify-harness.yaml)
CHECKS: sast/boundaries/dupes/mutate all empty in harness, skipped
SECURITY (risk: input): pass. `only` (tools/ghproject.py:351) is used only as a ticket-id filter, never in a path or command. No NOTE.
BREAK --pull with only a root path: `ghproject.py --pull /some/root` -> root=/some/root, only=None vs actual root=cwd, only="/some/root" -> T057
BREAK --pull with a flag before the id: `ghproject.py --pull --active T1` -> only=T1 vs actual only=None and root="T1" -> T058
FULL features suite: Ran 152 tests, OK

## Review
- tools/ghproject.py:351 - id parsing takes any token after `--pull`; manual forms `--pull <root>` and `--pull --active <id>` misparse (T057, T058); gate/skill form `root --pull id` is correct
- tools/ghproject.py:94 - fallback issue body wording for un-ticketed rows; text-only change
