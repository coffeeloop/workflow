---
id: T147
epic: E03
status: done
depends_on: [T125]
ui: false
risk: [io, input]
---
## Goal
`wf ship T<nnn>` takes a verified ticket from the done gate to merged on main by script, with no model, so any host (and
autorun, T126) can ship unattended. It ends with one `SHIP T<nnn>: merged (PR #<n>)` or `SHIP T<nnn>: stopped <reason>` line (0008 D3).

## Out of scope
- autorun calling it, `auto_ship: false`, and queuing tickets in /ticket (T126). Calling `wf ship` is itself the approval to merge, like /ship.
- /build and /ship keep their own steps until T132.
- The model-written `## Review` section: a scripted ship neither writes nor requires one (the gate doesn't either).
- Updating the installed Claude plugin after a merge (/ship step 8, Claude-only).

## Design input
DESIGN INPUT: D1, D2, D3 asked
- D1 What happens after a ticket passes in an unattended run: a scripted ship step with no model, split from T126 into its own ticket that goes first (user 2026-12-15)
- D2 What the scripted ship does with the resume note in docs/STATUS.md: replace it with a short scripted note, facts only: ticket shipped, PR link, fix rounds, new backlog rows from the breaker, next command (user 2026-12-15)
- D3 Wording of the final line: `SHIP T<nnn>: merged (PR #<n>)` / `SHIP T<nnn>: stopped <reason>`, reasons such as `gate`, `checks test`, `push`, `ci fail`, `merge`; detail lines are printed above it (user 2026-12-15)

## Assumptions
- [x] A1 Interface: `tools/ship.py` (mode 0755), reached as `wf ship T<nnn> [--root DIR] [--timeout S]`; `--timeout` is passed to `wf ci-wait` (its default otherwise). The id must fully match `T\d+` (`re.fullmatch`, so no trailing newline), else usage error, exit 2.
- [x] A2 Exit 0 only for `merged`; 1 for `stopped`; 2 for an unknown ticket (`stopped unknown ticket`) or bad arguments. Exactly one `SHIP` line, always last. No tracebacks: a missing `gh` or a failing git/gh command is a `stopped` reason with a `REASON` line above it.
- [x] A3 Other tools run as `<clone>/bin/wf <verb>` subprocesses (tools may not import each other); their output lines are printed. `gh` and `git` are called directly with argument lists, never through a shell.
- [x] A4 Start checks, nothing changed on refusal: status `draft`/`stuck` -> `stopped draft`/`stopped stuck`; current branch doesn't carry the ticket id as a whole token (main included) -> `stopped not on ticket branch`; no `origin` -> `stopped no origin`; no `gh` on PATH -> `stopped no gh`; changed or untracked files outside `docs/` and `.claude/` -> `stopped dirty tree`.
- [x] A5 Order: gate -> changelog, version, ledger (one commit) -> re-run checks -> gate -> `done` commit -> push -> PR -> resume note commit -> push -> ci-wait -> merge -> main. Checks run again because gate.py's `fresh` treats a CHANGELOG or plugin.json change as a code change, so the verifier's evidence goes stale and the pre-push hook would refuse the push.
- [x] A6 The first gate runs before any edit and is skipped when CHANGELOG.md already has this ticket's line (an earlier ship got past it). The second gate always runs. Either failing -> its REASON lines, `stopped gate`, and the ticket is not `done`.
- [x] A7 Checks: `wf run-verb <verb> --ticket <id>` for each harness `gate_verbs` (default: `test`, `e2e` when defined) plus `lint` when defined, then `wf smoke --ticket <id>` when `smoke:` has build and preview. First failure -> `stopped checks <verb>` (`checks smoke`), not `done`, not pushed.
- [x] A8 Changelog line as /ship step 4: `- <date> <id>: <first sentence of Goal>` at the top of the list; file created with `# Changelog` if missing. Version: when `.claude-plugin/plugin.json` exists, plugin files (`.claude-plugin/ skills/ agents/ hooks/ tools/ bin/ templates/`) changed since `origin/main` and the version still equals origin/main's, the patch number goes up by one; only the version value changes in the file. Ledger: `wf ledger --ship`.
- [x] A9 Done: ticket `status: done`, the backlog row's status cell `done` (no row or no table: skipped with a `WARN`), `wf render-status`.
- [x] A10 Commits stage only paths this ship owns: the ticket, docs/backlog.md, docs/STATUS.md, docs/site, docs/logs/<id>.md, docs/ledger.jsonl, docs/RETRO.md, CHANGELOG.md, .claude-plugin/plugin.json, .claude/github-project.json. Other uncommitted files under docs/ or .claude/ stay uncommitted and are named in a `WARN` line.
- [x] A11 PR: reuse the branch's open PR, else `gh pr create --base main` with title `<id>: <first sentence of Goal>` (cut to 200 characters) and a body of Goal, the latest RESULT lines, and `Closes #<issue>` when .claude/github-project.json has one for the ticket.
- [x] A12 Resume note (D2): replaces everything between the `# Status` heading and `<!-- BOARD:START -->`; text below the marker is untouched. The PR link is only known after the PR exists, so the note is its own commit, pushed before ci-wait. `Next:` is `/clear`, then `/ticket`.
- [x] A13 Merge only when `wf ci-wait <pr> --sha <HEAD>` exits 0 (no CI configured counts as pass there, as today). Exit 1/2/3 -> `stopped ci fail|ci error|ci timeout`; the PR stays open. Merge is `gh pr merge <pr> --merge --delete-branch`; failure -> `stopped merge`. Never force-push, never reset.
- [x] A14 After merging: `git switch main`, `git pull --ff-only`. If that fails -> `REASON PR #<n> is merged, ...` and `stopped pull`, so autorun doesn't start the next ticket from an old main.
- [x] A15 Running it again after a stop is safe: no second changelog line, version bump or PR; empty commits are skipped.

## Edge cases
- happy path on a non-plugin repo and on a plugin repo -> S1, S2
- unverified ticket, stale or failing evidence, ui ticket without LOOKED -> S3 (gate decides)
- checks fail after the changelog commit -> S4
- CI fail / timeout, refused push, merge conflict, missing gh -> S5
- re-run after a stop -> S6
- draft, stuck, wrong branch, dirty tree, unknown or malformed id, no origin -> S7
- someone else's uncommitted docs, secrets lying around -> S8 (only owned paths are staged)
- STATUS.md without a note or with auto-backstop entries below the board -> S1 (only the part above the marker changes)
- goal text with quotes, `$()` or backticks in PR title/body -> S8 (argument lists, no shell)
- two ships at once -> ruled out: single user, autorun runs one ticket at a time

## Files
budget: 400
- tools/ship.py (new, mode 0755)
- features/test_T147_wf_ship.py (base-validator)

## Reuse
- tools/wfcore/edit.py:9 `wf.set_field` -> use for `status: done`
- tools/wfcore/tables.py:27 `wf.table` -> use for the backlog row's line index and columns (no row writer exists)
- tools/wfcore/ticket.py:20 `wf.read`, `wf.sections`, `wf.RES` -> use for Goal and RESULT lines
- tools/wfcore/gitio.py:14 `wf.git_out` -> use for read-only git queries
- tools/wfcore/tables.py `wf.findings` -> use for the breaker rows in the resume note
- tools/wfcore/yamlish.py:73 `wf.harness` -> use for gate_verbs, verbs, smoke
- tools/gate.py, run_verb.py, smoke.py, ledger.py, render_status.py, ci_wait.py -> via `bin/wf` subprocess (A3)
- tools/run.py `tid_arg`, `end`, `wf_run` -> pattern only (tools may not import each other)
- features/test_T121_pre_push_hook.py:24 bare-origin repo, features/test_T109_ci_wait.py:14 fake `gh` -> test fixture patterns
- none found for: changelog line, version bump, setting a backlog row's status

## Dependencies
none

## Scenarios
Scenario: S1 A verified ticket is merged by script
  Given a repo with a bare `origin`, ticket T999 (`verifying`, passing `## Verify` with `fix round 1`, fresh `test` evidence) on branch `feat/T999-x`, a backlog row for it plus one `(from T999)` row T1001, a STATUS.md with an old note and text below the board, and a stub `gh` that merges into origin
  When `bin/wf ship T999 --root <repo>` runs
  Then the last line is `SHIP T999: merged (PR #7)`, exit 0; origin/main has the ticket and its backlog row as `done` and one `T999:` changelog line; the resume note names T999, the PR link, 1 fix round, T1001 and `/ticket`, the old note is gone, the text below the board is unchanged; the repo is on `main` at origin/main with a clean tree
  Fails if: anything above is missing on origin/main, the old note survives, text below the board changes, or the repo isn't on an up-to-date main

Scenario: S2 Plugin repos get one version bump, others none
  Given S1's repo with `.claude-plugin/plugin.json` 0.2.9 and (a) a changed `tools/` file, (b) version already raised to 0.3.0 on the branch, (c) only non-plugin files changed
  When `wf ship T999` runs in each
  Then origin/main has version (a) 0.2.10, (b) 0.3.0, (c) 0.2.9, and the other keys in plugin.json are unchanged
  Fails if: a version differs, or the file is otherwise rewritten

Scenario: S3 The done gate decides
  Given T999 whose latest `## Verify` has (a) no RESULT lines, (b) `RESULT S1: fail`, or (c) `ui: true` without `LOOKED`
  When `wf ship T999` runs in each
  Then gate's REASON line is printed, the last line is `SHIP T999: stopped gate`, exit 1; no new commit, nothing pushed, no `gh` call that creates or merges, and the ticket is not `done`
  Fails if: anything is committed, pushed or merged, or the ticket becomes `done`

Scenario: S4 Checks run again on what is shipped
  Given T999 passes its gate but (a) the `test` verb or (b) the `lint` verb now fails
  When `wf ship T999` runs in each
  Then the last line is `SHIP T999: stopped checks test` / `stopped checks lint`, exit 1; the ticket is not `done` and nothing is pushed
  Fails if: the old evidence is trusted, or the branch is pushed or merged

Scenario: S5 Nothing merges unless CI and GitHub agree
  Given S1's repo where (a) a check fails, (b) checks stay pending past `--timeout 1`, (c) origin refuses the push, (d) `gh pr merge` fails, (e) `gh` is not on PATH
  When `wf ship T999` runs in each
  Then the last line is `SHIP T999: stopped ci fail`, `stopped ci timeout`, `stopped push`, `stopped merge`, `stopped no gh`; exit 1; origin/main is unchanged; no traceback; no forced push
  Fails if: origin/main moves, the reason differs, exit is 0, or a traceback appears

Scenario: S6 Running it again after a stop finishes the job once
  Given S5 (a) and S4 (a) each stopped, and the cause is then fixed
  When `wf ship T999` runs again
  Then it ends `SHIP T999: merged (PR #7)`; there is one T999 changelog line, one version bump and one `gh pr create` call in total
  Fails if: the second run is refused, or a changelog line, bump or PR is duplicated

Scenario: S7 Tickets that can't ship are refused before any change
  Given (a) status `draft`, (b) status `stuck`, (c) the repo on `main`, (d) a branch for T9990, (e) an untracked `src/new.py`, (f) no `origin`, (g) an id without a ticket, (h) ids `x1` and `T999\n`
  When `wf ship` runs in each
  Then the last line is (a) `stopped draft`, (b) `stopped stuck`, (c) and (d) `stopped not on ticket branch`, (e) `stopped dirty tree`, (f) `stopped no origin`, all exit 1; (g) `stopped unknown ticket`, exit 2; (h) exit 2 with no `SHIP` line; HEAD and files are unchanged and `gh` is never called
  Fails if: anything changes, `gh` is called, or a reason or exit code differs

Scenario: S8 Only the ticket's own files ship, and ticket text stays text
  Given S1's repo with an untracked `docs/private.md`, and a Goal starting `Keep "quotes" and $(touch pwned) and `touch pwned`. More.`
  When `wf ship T999` runs
  Then it merges; `docs/private.md` is still untracked locally, absent from origin/main and named in a `WARN` line; the PR title is `T999: ` plus that first sentence verbatim; no `pwned` file exists
  Fails if: the private file is committed, the title is altered, or the command in the text runs

## Base validation
TEST SHA: 36fb61a7018d0438b00c5cb68494d0e198315ea7
TESTS: features/test_T147_wf_ship.py
RESULT S1: fail   (base 0fe4338760155d310422ac7284c3a03bcb04c70e; expected: anything missing on origin/main; `wf ship` is an unknown verb)
RESULT S2: fail   (base; expected: versions differ)
RESULT S3: fail   (base; expected: no `SHIP T999: stopped gate` line)
RESULT S4: fail   (base; expected: no `stopped checks <verb>` line)
RESULT S5: fail   (base; expected: reasons differ)
RESULT S6: fail   (base; expected: second run refused)
RESULT S7: fail   (base; expected: reasons and exit codes differ)
RESULT S8: fail   (base; expected: does not merge)
TEST SHA: d832719a71bc9c63ba0591fb4c8a4916bc293acc
TESTS: features/test_T147_wf_ship.py
RESULT S1: fail   (base 36fb61a, fixed test in temp worktree; expected: `wf ship` is an unknown verb)
RESULT S2: fail   (base; expected: versions differ)
RESULT S3: fail   (base; expected: no `SHIP T999: stopped gate` line)
RESULT S4: fail   (base; expected: no `stopped checks <verb>` line)
RESULT S5: fail   (base; expected: reasons differ)
RESULT S6: fail   (base; expected: second run refused)
RESULT S7: fail   (base; expected: reasons and exit codes differ)
RESULT S8: fail   (base; expected: does not merge)

## Build notes
Clarified S1: fixture bug in features/test_T147_wf_ship.py:269; the text below the board stays byte-identical (A12), the test must compare with the original text (user 2026-12-15).
Implementation: tools/ship.py written; 19 of 20 tests pass, the only failure is this assertion.
All 20 tests pass; `test` (72), `features` (370) and `uvx ruff check .` are clean.
Least sure about:
- tools/ship.py:116 bump_version: compares against origin/main's version and plugin-file diff (S2 b/c edge cases).
- tools/ship.py:190 write_note: STATUS.md rewrite above the BOARD marker; odd STATUS layouts.
- tools/ship.py:245 ci-wait exit-code to reason mapping and re-run safety (A13, A15).

## Verify 2026-12-15
RESULT S1: pass
RESULT S2: pass
RESULT S3: pass
RESULT S4: pass
RESULT S5: pass
RESULT S6: pass
RESULT S7: pass
RESULT S8: pass
(features/test_T147_wf_ship.py passes inside the `features` run: 370 tests OK)
WARN .claude/github-project.json: not in ## Files
GUARD: 0 fail, 1 warn
RUN test: pass
RUN lint: pass
RUN features: pass
SMOKE: not configured (add `smoke:` to .claude/verify-harness.yaml)
Checks: sast, boundaries, dupes, mutate all empty in harness, none run.
Security (risk io, input): no shell use, argument lists only, ticket id fullmatch. NOTE tools/ship.py:41 git/gh subprocess calls (push, pr, merge) have no timeout; ci-wait has its own. Suspicion only, not a failure.
HELD 7
BREAK plugin.json with an earlier nested "version" key: {"engines":{"version":"1.0.0"},"version":"0.2.9"} -> expected top-level 0.2.9 bumped to 0.2.10 vs actual engines.version bumped to 1.0.1, top-level left at 0.2.9 (VERSION.search takes the first match, tools/ship.py:~110; no real caller found, so no `via`) -> no backlog
BREAK `--timeout abc` -> expected usage error exit 2 before any edit or push (A1/A2) vs actual the ship pushes, opens the PR, and only then stops with `stopped ci error` after ci_wait's argparse error (via user command `wf ship T999 --timeout abc`, tools/ship.py:--timeout is a plain string, passed through unvalidated) -> T148

## Review
tools/ship.py:251 - merge step: a non-zero `gh pr merge` after GitHub merged is reported as `stopped merge` -> T149
tools/ship.py:41 - git/gh calls have no timeout; a hung network call blocks an unattended ship -> T151
tools/ship.py:190 - resume note counts fix rounds from the ticket only, not docs/logs -> T150
tools/ship.py:119 - version bump edits the first `"version"` in plugin.json; right for this repo's file
tools/ship.py:239 - both pushes are plain `git push` of the ticket branch, never forced (read by hand; no test asserts it)
