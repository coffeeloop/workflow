---
id: T054
epic: -
status: done
depends_on: []
ui: false
risk: [io, input]
---
## Goal
`/autorun` ships the backlog unattended: `tools/autorun.py` starts one fresh headless `claude -p "/workflow:ticket T<nnn>"` session per eligible `planned` row, in backlog order, and stops at the first row that doesn't ship. It ends with a summary of what shipped and why it stopped.

## Out of scope
- Parallel sessions, resuming a stopped run (re-running `/autorun` starts from the backlog again).
- Cost accounting (ledger/retro already cover it); a per-session cap is a pass-through flag only.
- Clearing `stuck` or answering clarifications: those stay with the user.

## Assumptions
- [x] A1 Headless mode runs plugin commands: checked 2026-12-05 on Claude Code 2.1.332, the `claude -p` init event lists `workflow:ticket`, `workflow:build`, `workflow:ship`.
- [x] A2 Permission mode default is `auto` (user's choice, 2026-12-05); `--permission-mode <m>` overrides it and is passed through as given.
- [x] A3 The runner passes the row id explicitly (`/workflow:ticket T<nnn>`), so it knows which ticket each session owns.
- [x] A4 Eligible row = status `planned` and every id in `Depends on` (`-` = none; comma/space separated) has status `done` or `dropped`. Rows with unmet deps are skipped, not stopped on.
- [x] A5 "Shipped" = after the session the row's status in docs/backlog.md is `done` and the repo is on `main` (/ship ends there). Checked before markers, so a resolved marker in an old section doesn't stop a shipped ticket.
- [x] A6 Not shipped: ticket `status: stuck` -> `stuck`; else text `[BLOCKED]` -> `blocked`; else `[CLARIFICATION NEEDED]` -> `clarification`; else -> `ship failed` with the session exit code, row status and branch.
- [x] A7 Each session gets env `WF_AUTORUN=1`; ticket and build skills read it as "no one to ask": any question (including the `ui_review` look) becomes `[CLARIFICATION NEEDED]` in the ticket and the session stops.
- [x] A8 Output lines: `SHIPPED T<nnn>`, `STOP T<nnn>: <reason>` or `STOP: <reason>`, last line `SUMMARY: shipped <n> (<ids>); stopped: <reason>`. Exit 0 for `no planned rows` / `max <n> reached`, 1 otherwise.
- [x] A9 `claude` is found on PATH (tests shim it, like `gh` in T038); no hardcoded path.
- [x] A10 `/autorun` is user-typed only (`disable-model-invocation: true`) and runs the tool in the background, then relays its STOP and SUMMARY lines.

## Edge cases
- empty backlog / no planned rows -> S1 (`STOP: no planned rows`, no session)
- planned row with unmet deps -> S2
- blocked / clarification / stuck -> S3
- session exits non-zero, or row not done, or left off main -> S4
- unknown/hostile flag values (`--max 0`, `--max abc`) -> S6 (argparse error, no session)
- dirty working tree before a session -> S7
- runaway loop on the same row -> ruled out: any non-shipped row stops the run; a shipped row is `done` and never re-picked
- concurrent autoruns -> out of scope: single user

## Files
budget: 350
- tools/autorun.py
- skills/autorun/SKILL.md
- skills/ticket/SKILL.md
- skills/build/SKILL.md
- features/test_T054_autorun.py

## Reuse
- tools/wflib.py:26 `read()`, :68 `sections()` -> ticket frontmatter/status
- tools/wflib.py:22 `MARKERS`, :21 `BLOCKED` -> marker detection
- tools/ghproject.py:47 `backlog_rows()` -> pattern only (tools may not import each other; it also drops `Depends on`), write a small header-keyed parser in autorun.py
- features/test_T038_issue_pull.py:12 FAKE_GH PATH shim -> same pattern for a fake `claude`
- tools/gate.py:145 result-line style

## Dependencies
none

## Scenarios
Scenario: S1 Ships eligible rows in backlog order, then stops cleanly
  Given a clean git repo on main whose backlog has planned rows T101, T102 (no deps) and a fake `claude` that marks the named row done and commits on main
  When `python3 tools/autorun.py <repo>` runs
  Then the fake is called twice with `-p "/workflow:ticket T101"` then `-p "/workflow:ticket T102"`, output has `SHIPPED T101`, `SHIPPED T102`, `STOP: no planned rows`, `SUMMARY: shipped 2 (T101 T102); stopped: no planned rows`, exit 0
  And with no planned rows at all, no session starts and the output is `STOP: no planned rows`, exit 0
  Fails if: rows run out of order, a session runs after the backlog is exhausted, or a SHIPPED/SUMMARY line is missing

Scenario: S2 Skips rows whose dependencies are not done
  Given planned T201 depending on planned T203, planned T202 with no deps, and T203 depending on `done` T200
  When autorun runs with a fake that ships every row it is given
  Then sessions run for T202, T203, then T201 (now unblocked), in that order
  Fails if: T201 runs before T203 is done, or a row with unmet deps stops the run

Scenario: S3 Stops on a stop marker
  Given planned rows T301, T302 and a fake that leaves T301 not done with its ticket containing `[BLOCKED] fp=abc` (case b: `[CLARIFICATION NEEDED]`; case c: frontmatter `status: stuck` plus `[BLOCKED]`)
  When autorun runs
  Then only T301's session runs, output has `STOP T301: blocked` (b: `clarification`; c: `stuck`), the SUMMARY line names that reason, exit 1
  Fails if: T302 starts, the reason is wrong (stuck must win over blocked), or exit is 0

Scenario: S4 Stops when a ship fails
  Given planned rows T401, T402 and a fake that exits 3 leaving T401's row `building` on branch `feat/T401-x`, no markers
  When autorun runs
  Then only one session runs and output has a `STOP T401: ship failed` line naming exit 3, row `building` and branch `feat/T401-x`, exit 1
  And a fake that exits 0 with the row `done` but left on `feat/T401-x` also gives `STOP T401: ship failed`
  Fails if: T402 starts, or a non-main/not-done result counts as SHIPPED

Scenario: S5 Headless flags and environment
  Given one planned row and a fake that records its argv and env
  When autorun runs with defaults, then again with `--permission-mode dontAsk --max-budget-usd 4`
  Then the first call has `-p`, `/workflow:ticket T501`, `--permission-mode auto` and env `WF_AUTORUN=1`; the second has `--permission-mode dontAsk` and `--max-budget-usd 4`
  Fails if: permission mode is missing or not overridable, the budget isn't passed, or `WF_AUTORUN` isn't set

Scenario: S6 --max caps sessions; bad values are refused
  Given three planned rows and a shipping fake
  When autorun runs with `--max 2`
  Then exactly two sessions run, output has `STOP: max 2 reached`, exit 0
  And `--max 0` or `--max abc` exits non-zero before any session runs
  Fails if: a third session starts, or a bad value starts a session

Scenario: S7 Refuses to start a session on a dirty tree
  Given planned rows and an uncommitted change in the repo
  When autorun runs
  Then no session runs, output has `STOP: dirty tree`, exit 1
  And with a fake that ships T701 but leaves an untracked file, T702 does not start and output has `STOP: dirty tree` after `SHIPPED T701`
  Fails if: a session starts on a dirty tree

Scenario: S8 /autorun command and headless rule are wired
  Given the plugin's skills
  When reading skills/autorun/SKILL.md, skills/ticket/SKILL.md and skills/build/SKILL.md
  Then autorun's frontmatter has `disable-model-invocation: true` and its body runs `${CLAUDE_PLUGIN_ROOT}/tools/autorun.py`; ticket and build each say that under `WF_AUTORUN` a question becomes `[CLARIFICATION NEEDED]` and the session stops
  Fails if: the command is missing, model-invocable, or a skill would still ask a question headless

## Base validation
TEST SHA: 5a172dc6640f9b29a712f236041e1e5e525bcfec
TESTS: features/test_T054_autorun.py
RESULT S1: fail   (base; tools/autorun.py missing; expected: rows out of order / no SHIPPED+SUMMARY)
RESULT S2: fail   (base; tools/autorun.py missing; expected: unmet-dep rows not skipped)
RESULT S3: fail   (base; tools/autorun.py missing; expected: no STOP reason / T302 starts)
RESULT S4: fail   (base; tools/autorun.py missing; expected: no ship-failed stop)
RESULT S5: fail   (base; tools/autorun.py missing; expected: permission mode/budget/WF_AUTORUN not passed)
RESULT S6: fail   (base; tools/autorun.py missing; expected: no --max cap / bad value not refused with argparse error)
RESULT S7: fail   (base; tools/autorun.py missing; expected: no dirty-tree stop)
RESULT S8: fail   (base; skills/autorun/SKILL.md missing; expected: command missing, skills lack WF_AUTORUN rule)

## Build notes
Least sure about:
- tools/autorun.py:finish exit-code expression (0 only for clean stops); tools/autorun.py:not_shipped_reason marker search scans whole ticket text

## Verify 2026-12-05
GUARD: 0 fail, 0 warn
CHANGED: skills/autorun/SKILL.md skills/build/SKILL.md skills/ticket/SKILL.md tools/autorun.py
RESULT S1: pass
RESULT S2: pass
RESULT S3: pass
RESULT S4: pass
RESULT S5: pass
RESULT S6: pass
RESULT S7: pass
RESULT S8: pass
RUN test: pass
RUN lint: fail
ERROR EXE001 Shebang is present but file is not executable --> tools/autorun.py:1:1
ERROR RUF100 Unused `noqa` directive (non-enabled: E402) --> tools/autorun.py:16:21
SMOKE: not configured (exit 0)
checks: sast/boundaries/dupes/mutate all empty, skipped
security: see NOTE below
NOTE security: subprocess uses argv lists (no shell), row IDs regex-validated (autorun.py:39,41,55,107); no concrete issue.

fix round 1

## Verify 2026-12-05 (after fix round 1)
GUARD: 0 fail, 0 warn
CHANGED: skills/autorun/SKILL.md skills/build/SKILL.md skills/ticket/SKILL.md tools/autorun.py
RESULT S1: pass
RESULT S2: pass
RESULT S3: pass
RESULT S4: pass
RESULT S5: pass
RESULT S6: pass
RESULT S7: pass
RESULT S8: pass
(python3 -m unittest features.test_T054_autorun -v: 13 tests OK)
RUN test: pass
RUN lint: pass
typecheck, e2e: not configured
SMOKE: not configured (add `smoke:` to .claude/verify-harness.yaml) (exit 0)
checks: none configured
NOTE security: subprocess argv lists, no shell; no concrete issue.
BREAK claude missing from PATH: no claude binary -> clean STOP + SUMMARY vs actual: FileNotFoundError traceback (tools/autorun.py:106) -> T055
BREAK planned rows blocked by missing or cyclic deps -> distinct stop reason vs actual: STOP: no planned rows, exit 0 -> T056

## Review
- tools/autorun.py:107 - starts `claude -p` with `--permission-mode auto` (unattended edits, git and merges); argv list, no shell; a missing binary raises a traceback -> T055
- tools/autorun.py:63 - stop reason scans the whole ticket text, so a ticket that only mentions `[BLOCKED]` is labelled blocked; label only, the row still isn't done
- tools/autorun.py:93 - exit 0 only for `no planned rows` / `max N reached`; planned rows held by missing or cyclic deps also end as `no planned rows` -> T056
- tools/autorun.py:104 - `--permission-mode` and `--max-budget-usd` pass through unvalidated; `claude` validates them
- skills/ticket/SKILL.md, skills/build/SKILL.md - headless rule turns every question (incl. `ui_review`) into `[CLARIFICATION NEEDED]`; not yet exercised by a real headless run
