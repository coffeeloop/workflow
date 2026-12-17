---
id: T126
epic: E03
status: done
depends_on: [T125, T147]
ui: false
risk: [io]
---
## Goal
`/autorun` ships queued tickets unattended: for each one it runs `wf run`, then `wf ship`, with no `claude -p` session of its own.
`/ticket --queue` stops once a ticket is ready and puts it in that queue, so several tickets can be prepared and shipped in one run.

## Out of scope
- autorun writing or interviewing for tickets; `planned` rows are never started.
- /build and /ship using `wf run` / `wf ship` (T132). Parallel runs.
- Timeouts and the merge-cleanup misreport inside `wf ship` (T149, T151); two unmerged tickets in one PR (T139).
- A cost cap: autorun no longer starts claude itself, and `wf run` has no budget option.

## Design input
DESIGN INPUT: D1, D2 asked
- D1 How to tell /ticket to queue instead of build: a flag, `/ticket --queue [T<nnn>]`; plain /ticket still builds and merges straight away with no extra question (user 2026-12-16)
- D2 What autorun does with a ticket that passed but needs the user before merging (`auto_ship: false`, or `ui: true` waiting for "looks right?"): park it and go on. Print `PASSED T<nnn>: waiting for you (auto_ship off)` or `(ui look)`, leave it on its branch, take the next queued ticket that doesn't depend on it. A ticket that fails or is blocked still stops the whole run (user 2026-12-16)

## Assumptions
- [x] A1 A queued ticket (file and failing tests) stays on its branch `feat/T<nnn>-<slug>`. Its tests can't sit on main: CI runs every file in features/, so the next PR would fail. Main only gets the backlog row set to `ticketed`, as a local commit that rides along in the next PR.
- [x] A2 Queueing is a script, `tools/enqueue.py` (mode 0755; not `queue.py`, which would shadow the stdlib module), reached as `wf enqueue T<nnn> [--root DIR]`. It ends with one line, `QUEUE T<nnn>: queued (<branch>)` exit 0, or `QUEUE T<nnn>: refused <reason>` exit 1; a malformed id is a usage error, exit 2. Reasons: `not on ticket branch`, `unknown ticket`, `not ready`, `dirty tree`, `no backlog row on main`. A refusal changes nothing and leaves the same branch checked out.
- [x] A3 On success enqueue switches to `main`, changes only that row's status cell, commits only docs/backlog.md (`docs: queue T<nnn>`), and stays on `main`. Row already `ticketed`: queued, no new commit.
- [x] A4 In queue mode /ticket leaves the row alone on the ticket branch, so main and the branch don't both edit it.
- [x] A5 autorun takes rows with status `ticketed` on main, in backlog order, whose deps are all `done`/`dropped` on main, which have a local `feat/T<nnn>-*` branch, and whose ticket on that branch is `ready`. A `ticketed` row without a branch prints `SKIP T<nnn>: no branch`; one whose ticket isn't `ready` prints `SKIP T<nnn>: <status>`. Each prints at most once per run.
- [x] A6 Before the first ticket: `STOP: not on main`, `STOP: dirty tree`, or, with an `origin`, `STOP: main can't fast-forward to origin` when `git pull --ff-only origin main` fails (local main being ahead is fine). The dirty-tree check repeats before every ticket.
- [x] A7 For each ticket: switch to its branch and merge `main` into it, so it builds on what shipped before it. A conflict: `git merge --abort`, switch back to main, `STOP T<nnn>: merge conflict with main`. Then `wf run T<nnn>`, then `wf ship T<nnn>`, both as `<clone>/bin/wf` subprocesses with `--root`; their lines are printed as they come.
- [x] A8 Verdicts come from the last `TICKET T<nnn>:` / `SHIP T<nnn>:` line together with the exit code. Shipped needs `merged` and exit 0, and prints `SHIPPED T<nnn>`. Otherwise `STOP T<nnn>: <reason>`: for `wf run` the text after `stopped `, or `fail (<n> rounds)`; for `wf ship`, `ship <text after stopped>`; without a result line, `run no result line` / `ship no result line`. The ticket's branch stays checked out for the user.
- [x] A9 Parking: after `wf run` passes, a ticket with `ui: true`, `ui_review` not `off` and no `LOOKED` in its latest Verify is parked as `ui look`; else `auto_ship: false` parks it as `auto_ship off`. `wf ship` isn't called. Leftover changes to the ticket, docs/backlog.md and docs/logs/<id>.md are committed on its branch; anything else uncommitted is `STOP T<nnn>: dirty tree`. Then back to `main`. Its status is now `verifying`, so a later autorun skips it.
- [x] A10 End: no ready queued ticket left -> `STOP: no queued tickets`, exit 0 (replaces `no planned rows`); ready ones left but none eligible -> `STOP: unmet deps (<ids>)`, exit 1; `STOP: max <n> reached`, exit 0. Last line as before, `SUMMARY: shipped <n> (<ids>); stopped: <reason>`, with `parked <n> (<ids>); ` before `stopped` only when something was parked.
- [x] A11 Options: `[root] [--max N] [--host H] [--timeout S]`; host and timeout go to `wf run` only. `--permission-mode` and `--max-budget-usd` are removed (usage error, exit 2), since they only fed the dropped claude call. The duplicate-id `WARN` stays.
- [x] A12 guard_diff today fails every `features/` file changed since the TEST SHA, so a queued ticket would fail as soon as another ticket's tests reached it from main. Fix: a path not in the ticket's own TESTS is ignored when its content equals main's (`--base`: the merge-base; else `origin/main`, else `main`) and the ticket's TEST SHA had not itself changed it compared with where the branch left main. The ticket's own TESTS are never exempt.
- [x] A13 A queued or parked ticket's file isn't on main, so `/build T<nnn>` and `/ticket T<nnn>` first switch to its `feat/T<nnn>-*` branch when one exists; /build also merges `main` into it.
- [x] A14 Tests of done tickets that pin the old behaviour are amended in the base-validation commit and listed in TESTS: T054, T055, T085, T088 (drop cases of the old claude loop, port the rest to `ticketed` rows), T123 (the ticket skill's verb set gains `enqueue`). No behaviour that stays may lose its test.

## Edge cases
- empty queue, only planned rows -> S2
- escaped pipes in goals, duplicate ids -> S2 and the ported T085/T088 tests
- missing, cyclic or parked dependencies -> S2, S3
- second ticket queued before the first one merged -> S1, S7
- build fails, clarification, blocked, stuck, CI fail, crash without a result line -> S4
- dirty tree, wrong branch, diverged main, merge conflict -> S5
- queueing twice, queueing a draft, no row -> S6
- builder reverting a test to main's version to escape the lock -> S7
- two parked tickets whose breaker rows got the same new id -> ruled out: the second merge conflicts in docs/backlog.md and stops there
- two autoruns at once -> ruled out: single user
- autorun killed midway -> ruled out: the ticket is `building`, so the next run skips it and `/build T<nnn>` resumes it

## Files
budget: 400
- tools/autorun.py
- tools/enqueue.py (new, mode 0755)
- tools/guard_diff.py
- skills/autorun/SKILL.md
- skills/ticket/SKILL.md
- skills/build/SKILL.md
- README.md
- features/test_T126_autorun_on_wf_run.py (base-validator)
- features/test_T054_autorun.py, features/test_T055_autorun_clean_stops.py, features/test_T085_shared_backlog_parser.py, features/test_T088_duplicate_id_rows.py, features/test_T123_callers_use_wf.py (base-validator)

## Reuse
- tools/autorun.py:30 `backlog()`, :42 `next_eligible()`, `finish()` -> extend
- tools/wfcore/tables.py:27 `wf.table`, :34 `wf.duplicates`, `wf.CELL_SPLIT` -> use for reading the table and the status cell
- tools/ship.py `mark_done` (status cell rewrite), `dirty_paths`, `tid_arg` (`re.fullmatch`) -> pattern only, tools may not import each other; if the cell rewrite is needed twice, move it to tools/wfcore/edit.py as a shared helper and add that file under Off-plan edits
- tools/wfcore/gitio.py:14 `wf.git_out` -> use for read-only git queries
- tools/wfcore/ticket.py `wf.FM`, `wf.read` -> use for ticket status; tools/gate.py:169 `newly_done` shows reading a ticket from another commit with `git show`
- tools/gate.py:130 LOOKED check -> same condition for parking
- features/test_T147_wf_ship.py (bare origin, `gh` stub), features/test_T125_wf_run.py (fake `claude` by role) -> fixture patterns

## Dependencies
none

## Scenarios
Scenario: S1 Queued tickets ship one after the other
  Given a repo with a bare `origin`, a stub `gh` that merges into it, a fake `claude` whose builder commits code and whose verifier runs the Guard and Run_verb commands it is given, and T901 and T902 each `ready` on its own `feat/` branch (both branched before either merged, each with its own features/ test), rows `ticketed` on main
  When `wf autorun <repo>` runs
  Then stdout has `SHIPPED T901`, then `SHIPPED T902`, `STOP: no queued tickets`, and last `SUMMARY: shipped 2 (T901 T902); stopped: no queued tickets`, exit 0; origin/main has both tickets and rows `done` and both tickets' code; the repo is on a clean `main`; no `claude` call contains `/workflow:ticket`
  Fails if: either ticket isn't merged, T902 is built without T901's code, the order or lines differ, or a /ticket session is started

Scenario: S2 Only ready, queued rows whose dependencies are done are started
  Given rows T901 `planned`, T902 `ticketed` without a branch, T903 `ticketed` with its ticket `building`, T904 `ticketed` and ready but depending on T905, T905 `ticketed` and ready with an escaped pipe in its goal; and separately (b) only T906, ready, depending on a missing T999, and (c) only `planned` rows
  When `wf autorun` runs in each
  Then T905 then T904 ship, T901-T903 are never started, `SKIP T902: no branch` and `SKIP T903: building` each appear once, exit 0; (b) `STOP: unmet deps (T906)`, exit 1, no agent started; (c) `STOP: no queued tickets`, `SUMMARY: shipped 0 (); stopped: no queued tickets`, exit 0
  Fails if: a planned, branchless, unready or blocked row is started, or a line or exit code differs

Scenario: S3 A ticket that needs the user is parked and the run goes on
  Given (a) `auto_ship: false` with T901, T902 ready and T903 ready but depending on T901; (b) default harness with T901 `ui: true` and T902 not
  When `wf autorun` runs in each
  Then (a) `PASSED T901: waiting for you (auto_ship off)`, the same for T902, `STOP: unmet deps (T903)`, `SUMMARY: shipped 0 (); parked 2 (T901 T902); stopped: unmet deps`, and `gh` is never called; (b) `PASSED T901: waiting for you (ui look)`, `SHIPPED T902`, `SUMMARY: shipped 1 (T902); parked 1 (T901); stopped: no queued tickets`, exit 0; parked tickets are `verifying` with their Verify section committed on their branch; the repo is on a clean `main`; running (b) again starts no agent
  Fails if: a parked ticket is merged, pushed or rebuilt, its results are left uncommitted, or the run stops at it

Scenario: S4 A ticket that fails stops the run
  Given T901 and T902 ready, where T901 (a) fails verify in every round, (b) ends in a builder clarification, (c) has `claude` missing from PATH, (d) passes but its CI check fails
  When `wf autorun` runs in each
  Then T902 is never started, exit 1, the last line starts `SUMMARY: shipped 0 ()`, and the stop line is (a) `STOP T901: fail (3 rounds)`, (b) `STOP T901: clarification`, (c) `STOP T901: builder no claude binary`, (d) `STOP T901: ship ci fail`; no traceback
  Fails if: T902 is started, T901 is reported as shipped, or a reason or exit code differs

Scenario: S5 autorun refuses an unsafe starting point and respects its limits
  Given T901 and T902 ready and (a) an untracked file, (b) another branch checked out, (c) local main and origin/main diverged, (d) T901's branch conflicting with main, (e) `--max 1`, (f) `--max 0`, `--max abc`, `--permission-mode auto`, `--max-budget-usd 4`
  When `wf autorun` runs in each
  Then (a) `STOP: dirty tree`, (b) `STOP: not on main`, (c) `STOP: main can't fast-forward to origin`, (d) `STOP T901: merge conflict with main` with no merge in progress and `main` checked out, all exit 1 with no agent started; (e) ships T901 only, `STOP: max 1 reached`, exit 0; (f) exit 2, nothing started
  Fails if: an agent starts in (a)-(d) or (f), a half-finished merge is left behind, or a line or exit code differs

Scenario: S6 `wf enqueue` puts a ready ticket in the queue
  Given T901 `ready` and committed on `feat/T901-x`, its row `planned` on main; and variants: ticket `draft`, `main` checked out, uncommitted change, no row on main, id `x1`, and T901 already queued
  When `wf enqueue T901` runs in each
  Then the first prints `QUEUE T901: queued (feat/T901-x)`, exit 0, leaves `main` checked out and clean with one new commit that changes only T901's status cell to `ticketed`, and the ticket file and its tests are not on main; the variants print `refused not ready`, `refused not on ticket branch`, `refused dirty tree`, `refused no backlog row on main` (exit 1, same branch, no commit); `x1` exits 2; already queued (run again from its branch) prints `queued` with no new commit
  Fails if: the tests reach main, another row or file changes, or a refused call changes anything

Scenario: S7 The test lock ignores what came from main and nothing else
  Given T902's branch, base-validated before T901 merged, with main (now holding features/test_T901_x.py and an older test T901 changed) merged into it; and variants where T902's builder (a) edits its own test, (b) edits features/test_T901_x.py, (c) deletes an older features/ test, (d) puts an older test back to main's version after T902's own TEST SHA commit had changed it without listing it in TESTS
  When `wf guard-diff <T902 ticket>` and `wf guard-diff --base origin/main` run in each
  Then without a variant both exit 0 with no FAIL line, and the first one's `CHANGED:` line doesn't name T901's code; each variant exits 1 with a `FAIL` line naming the file
  Fails if: merged-in tests are reported as tampering, or any of (a)-(d) passes

Scenario: S8 The skills know the queue
  Given the skills shipped in this repo
  When their text is read
  Then ticket/SKILL.md has `--queue` in its argument-hint, calls `${CLAUDE_PLUGIN_ROOT}/bin/wf enqueue`, and says queue mode doesn't start /build; ticket and build tell Claude to switch to an existing `feat/T<nnn>-*` branch first; autorun/SKILL.md describes queued tickets, names no removed option, and gives a next step for `PASSED`, `merge conflict`, `not on main`, `no claude binary` and `unmet deps`
  Fails if: any of these is missing, or autorun/SKILL.md still says it runs `/ticket` or `planned` rows

## Base validation
TEST SHA: 22db58638049e9acf797a1a76161a7d023de9504
TESTS: features/test_T126_autorun_on_wf_run.py features/t126_fixture.py features/test_T054_autorun.py features/test_T055_autorun_clean_stops.py features/test_T085_shared_backlog_parser.py features/test_T088_duplicate_id_rows.py features/test_T123_callers_use_wf.py
RESULT S1: fail   (base; expected: either ticket isn't merged, T902 is built without T901's code, the order or lines differ, or a /ticket session is started: autorun reads only planned rows, prints STOP: no planned rows)
RESULT S2: fail   (base; expected: a planned/branchless/unready/blocked row is started or a line or exit code differs: no ticketed row is read, STOP: no planned rows)
RESULT S3: fail   (base; expected: no PASSED line, parked tickets not handled: autorun has no parking and reads no ticketed rows)
RESULT S4: fail   (base; expected: T901 not started, STOP T901 lines differ: autorun reads no queued tickets)
RESULT S5: fail   (base; expected: dirty/not-on-main/diverged/merge-conflict stops absent, --permission-mode and --max-budget-usd still accepted; --max 0/abc already exit 2)
RESULT S6: fail   (base; expected: unknown verb enqueue, no QUEUE line)
RESULT S7: fail   (base; expected: merged-in tests reported as tampering: FAIL features/test_old_b.py acceptance test changed since TEST SHA)
RESULT S8: fail   (base; expected: skills lack --queue, wf enqueue, branch switch; autorun skill still describes planned rows and removed options)

## Build notes
Off-plan edits: tools/wfcore/edit.py (new `set_cell`), tools/wflib.py (re-export), tools/ship.py (`mark_done` uses `set_cell`): the cell rewrite was needed twice (enqueue, ship).
Least sure about:
- tools/autorun.py:48 `ticket_on` writes a temp file under .git to reuse `wf.read` on a `git show` blob.
- tools/guard_diff.py:62 `from_main` exemption: compares content to origin/main (else main), so a stale origin/main would flag merged-in files.
- tools/enqueue.py:52 accepts building/verifying tickets as queueable, not only `ready`.

## Verify 2026-12-16
RESULT S1: pass
RESULT S2: pass
RESULT S3: pass
RESULT S4: pass
RESULT S5: pass
RESULT S6: pass
RESULT S7: pass
RESULT S8: pass
(S1-S8 covered by features/test_T126_autorun_on_wf_run.py, inside the features run below)
GUARD: 0 fail, 3 warn
WARN tools/ship.py: not in ## Files
WARN tools/wfcore/edit.py: not in ## Files
WARN tools/wflib.py: not in ## Files
RUN test: pass
RUN lint: pass
RUN features: pass
SMOKE: not configured (add `smoke:` to .claude/verify-harness.yaml)
Checks: sast/boundaries/dupes/mutate all empty in harness, skipped.
Security (risk: io): subprocess calls use arg lists, no shell; enqueue validates ticket id with fullmatch T\d+ and branch prefix. No findings.
BREAK CRLF backlog via user command `wf enqueue` tools/enqueue.py:62 (set_cell in tools/wfcore/edit.py): a docs/backlog.md with CRLF line endings -> only the status cell changes (per A3) vs actual every line is rewritten with LF -> T152
HELD 4
fix round 1: orchestrator probes after the pass found three defects (A2, A7, A8)

## Verify 2026-12-16 (round 2, after fix round 1)
RESULT S1: pass
RESULT S2: pass
RESULT S3: pass
RESULT S4: pass
RESULT S5: pass
RESULT S6: pass
RESULT S7: pass
RESULT S8: pass
(S1-S8 covered by features/test_T126_autorun_on_wf_run.py, inside the features run)
GUARD: 0 fail, 4 warn
WARN .claude/github-project.json: not in ## Files
WARN tools/ship.py: not in ## Files
WARN tools/wfcore/edit.py: not in ## Files
WARN tools/wflib.py: not in ## Files
RUN test: pass (75 tests OK)
RUN lint: pass
RUN features: pass (395 tests OK)
SMOKE: not configured (add `smoke:` to .claude/verify-harness.yaml)
Checks: sast/boundaries/dupes/mutate all empty in harness, skipped.
Security (risk: io): no shell=True/os.system/eval in changed tools; ticket ids validated with fullmatch T\d+ and regex-escaped-by-construction patterns. No findings.
BREAK local-main commits merged into the ticket branch count as builder changes via real caller tools/autorun.py:171 + tools/guard_diff.py:217: an unpushed main commit that adds a features/ test makes a queued ticket fail the guard vs ignored -> T153
HELD 11

## Review
- tools/guard_diff.py:43 - the test lock now exempts paths whose content equals main's; own TESTS and tests the TEST SHA commit changed stay locked
- tools/autorun.py:160 - switch, merge, run, ship loop; every non-`merged` ending has to stop the run
- tools/autorun.py:84 - decides park or merge; a wrong answer here merges a ticket the user wanted to see first
- tools/wfcore/edit.py:25 - off-plan shared cell writer, now also used by `wf ship` to set `done`
- tools/enqueue.py:33 - the only code that commits on local main
- tools/autorun.py:163 - a ticket whose branch can't be switched to still counts towards `--max`; harmless, the run stops there anyway
