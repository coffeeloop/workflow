---
id: T039
epic: -
status: done
depends_on: [T038, T041, T042]
ui: false
risk: [io]
---
## Goal
Ticket edits made on GitHub reach the pipeline before it reads a ticket: session start pulls every open ticket, /ticket and /build pull the ticket they work on, and gate.py pulls its ticket before checking it. Offline (or `WF_NO_GITHUB=1` with a board configured) the local copy is used with a `WARN` line; the test lock and the done gate never loosen because a pull failed (decision 0004).

## Out of scope
- Merge rules, protected parts, push-back: T038/T041/T042 (unchanged).
- pre_tool.py / post_tool.py reading the ticket on every tool call: no pull there (too slow per call); they read the copy the last pull point left.
- Decision 0004 status, README and docstring wording: T040.
- Batching the per-ticket `gh issue view` calls into one.

## Assumptions
- [x] A1 Session start: hooks/session_start.py runs `python3 <plugin>/tools/ghproject.py <root> --pull --active` as a subprocess (hooks may not import tools other than wflib) with a 30 s cap, before reading STATUS.md. `--active` makes pull skip tickets whose local `status:` is `done`. Any non-empty stdout lines of the pull are added to the injected context under `GitHub pull:`; the hook still exits 0 and still injects STATUS.md on any pull failure, crash or timeout. hooks.json SessionStart gets `"timeout": 45`.
- [x] A2 Timeout or crash of the pull subprocess at session start or in gate.py -> `WARN pull: timed out, using the local copy` (or `... failed, using the local copy`), local files untouched by the caller.
- [x] A3 gate.py: before `check()` reads the ticket, it runs `ghproject.py <root> --pull <id>` (id from the ticket file's frontmatter, else the file stem prefix) as a subprocess, 30 s cap, and passes its stdout lines through unchanged before the REASON/GATE lines. The gate's verdict and exit code come only from `check()` on the file as it is after the pull; a pull failure never adds or removes a REASON.
- [x] A4 Offline wording: when any ticket's pull failed (T038's `WARN T<nnn>: pull failed: ...` lines stay as they are), pull prints one more line at the end, `WARN pull: using the local copy for <comma-separated ids>`, exit 1 as before.
- [x] A5 `WF_NO_GITHUB=1` with `.claude/github-project.json` present: pull makes no `gh` call and prints exactly `WARN pull: WF_NO_GITHUB=1, using the local copy`, exit 0. Without the config file: nothing printed, exit 0 (T038 A1 unchanged), so repos without a board see no new noise.
- [x] A6 Test lock: pull never changes `## Base validation` pairs (T038 A7/T042), so locks read by pre_tool/post_tool come from the local pairs whether or not a pull ran; offline nothing is written. No hook change needed beyond A1.
- [x] A7 /build: step 1 (Start) runs `python3 ${CLAUDE_PLUGIN_ROOT}/tools/ghproject.py . --pull $ARGUMENTS` first, before reading the ticket's status. /ticket: revising (`/ticket T<nnn>` with an existing file) runs the same with `T<nnn>` before reading the ticket; a new ticket has no issue body yet, so nothing to pull. A `WARN` line from it is shown to the user in one line and work goes on with the local copy.
- [x] A8 Gate inside post_tool (the move to `done`): the pull may push the local text, with `status: done`, back to the issue before the gate decides; if the gate refuses, post_tool resets the local status and the next sync (render_status.py) corrects the issue. Accepted: the board is a mirror between syncs.

## Edge cases
- GitHub edit to an open ticket picked up at session start; done tickets skipped -> S1
- offline / gh fails at session start -> S2 (hook exits 0, STATUS still injected, WARN in context)
- gate sees a GitHub edit that changes its verdict -> S3
- gate offline: same verdict as with no board, never a pass from a failed pull -> S4
- WF_NO_GITHUB=1 with and without a board -> S5
- /build and /ticket revising pull first -> S6
- pull hangs -> A2 (subprocess cap; gh() itself has a 60 s per-call timeout caught as a pull failure); not tested: a 30 s sleep makes the suite slow
- ticket file without `id:` -> A3 stem prefix
- unknown/unsynced ticket id -> T038 S6 (prints nothing, exit 0)
- concurrent sessions pulling the same ticket -> out of scope: single user
- malformed github-project.json -> pull raises; caught by A2 as `failed, using the local copy` at session start and in gate

## Files
budget: 150
- tools/ghproject.py
- tools/gate.py
- hooks/session_start.py
- hooks/hooks.json
- skills/build/SKILL.md
- skills/ticket/SKILL.md

## Reuse
- tools/ghproject.py:281 `pull(root, only)` -> use; add `--active` filter and the A4/A5 lines
- tools/ghproject.py:322 `main()` arg parsing -> extend for `--active`
- hooks/post_tool.py:131 subprocess call of gate.py via `Path(wf.__file__).with_name(...)` -> same pattern for session_start.py and gate.py calling ghproject.py
- tools/wflib.py `read()` frontmatter, `tickets(root)` -> use for `--active` and gate's id
- features/test_T038_issue_pull.py fake-gh stub (PATH-prepended `gh` script logging calls) -> pattern for the acceptance tests
- none found for a session-start subprocess with timeout (searched: session_start, subprocess, timeout in hooks/)

## Dependencies
none

## Scenarios
Scenario: S1 Session start pulls open tickets
  Given a board config with T001 (`status: ready`, issue 1) and T002 (`status: done`, issue 2), both synced, and both issues' `## Goal` edited on GitHub
  When hooks/session_start.py runs with source `startup`
  Then T001's file has GitHub's Goal, T002's file is unchanged, gh never views issue 2, and the injected context contains `PULLED T001: goal` and still contains docs/STATUS.md
  Fails if: no pull runs at session start, done tickets are pulled, or the pull lines are missing from the context

Scenario: S2 Session start offline uses the local copy
  Given the same config and a `gh` that fails every call
  When hooks/session_start.py runs
  Then it exits 0, ticket files are byte-identical, and the injected context contains docs/STATUS.md and `WARN pull: using the local copy for T001`
  Fails if: the hook exits non-zero, drops STATUS.md, changes a file, or gives no WARN line

Scenario: S3 The done gate checks the GitHub version of its ticket
  Given a synced T001 whose GitHub body adds `- check the README wording` to `## Review`, while the local file has no such line
  When `gate.py docs/tickets/T001-*.md --root <root>` runs
  Then the ticket file contains the GitHub line, stdout has `PULLED T001: review` before a `REASON` line naming that check, and gh views only issue 1
  Fails if: the gate reads the stale local file, pulls other tickets, or prints the pull lines after the verdict

Scenario: S4 The done gate offline gives the local verdict, never a pass
  Given T001 whose local `## Verify` has `RESULT S1: fail`, a board config, and a `gh` that fails every call
  When gate.py runs on T001, and again with `WF_NO_GITHUB=1`
  Then both runs exit 1 with the same REASON lines, the offline run also prints `WARN pull: using the local copy for T001`, and the ticket file is unchanged
  Fails if: the offline run exits 0, its REASON lines differ from the no-board run, or no WARN is printed

Scenario: S5 WF_NO_GITHUB=1 says it uses the local copy only when a board exists
  Given a repo with `.claude/github-project.json` and one without it
  When `ghproject.py <root> --pull` runs with `WF_NO_GITHUB=1` in each
  Then with the config stdout is exactly `WARN pull: WF_NO_GITHUB=1, using the local copy`, without it stdout is empty, both exit 0, and gh is never called
  Fails if: gh is called, the board repo prints no WARN, or the board-less repo prints anything

Scenario: S6 /build and /ticket pull the ticket before reading it
  Given skills/build/SKILL.md and skills/ticket/SKILL.md
  When their text is read
  Then build step 1 (Start) contains `tools/ghproject.py . --pull $ARGUMENTS` before its status checks, and the ticket skill's Revising section contains `tools/ghproject.py . --pull T<nnn>`
  Fails if: either skill reads the ticket without pulling it first

## Base validation
TEST SHA: 79fb15a
TESTS: features/test_T039_pull_before_read.py
RESULT S1: fail   (base; expected: no pull runs at session start, done tickets are pulled, or the pull lines are missing from the context)
RESULT S2: fail   (base; expected: the hook exits non-zero, drops STATUS.md, changes a file, or gives no WARN line)
RESULT S3: fail   (base; expected: the gate reads the stale local file, pulls other tickets, or prints the pull lines after the verdict)
RESULT S4: fail   (base; expected: the offline run exits 0, its REASON lines differ from the no-board run, or no WARN is printed)
RESULT S5: fail   (base; expected: gh is called, the board repo prints no WARN, or the board-less repo prints anything)
RESULT S6: fail   (base; expected: either skill reads the ticket without pulling it first)

## Build notes
Least sure about:
- tools/gate.py:pull_first: gate prints pull output before REASON lines; ticket id read before check()
- hooks/session_start.py:pull_tickets: adds a generic WARN when pull exits non-zero without its own WARN line

## Verify 2026-12-05
RESULT S1: pass
RESULT S2: pass
RESULT S3: pass
RESULT S4: pass
RESULT S5: pass
RESULT S6: pass
GUARD: 0 fail, 0 warn
CHANGED: hooks/hooks.json hooks/session_start.py skills/build/SKILL.md skills/ticket/SKILL.md tools/gate.py tools/ghproject.py
RUN test: pass (72 tests)
RUN lint: pass
features/ (python3 -m unittest discover -s features -p "test_*.py"): 95 tests OK, T039 file 6 tests OK
SMOKE: not configured (add `smoke:` to .claude/verify-harness.yaml)
checks.*: all empty, skipped
Security (risk io): subprocess calls use argv lists, no shell, timeouts set; no issues.
BREAK gate id not matching T\d+: ticket with `id: T001a` -> `ghproject.py --pull T001a` drops the id (main() `T\d+` fullmatch), so all synced tickets are pulled; tools/ghproject.py main -> T049

## Review
- tools/gate.py:141 - gate now writes the ticket file (via pull) before deciding; inside post_tool's done move the pull can push `status: done` to the issue before a refusal (A8, accepted)
- hooks/session_start.py:21 - subprocess call of a tool from a hook (layer rule allows wflib imports only; this is a subprocess, same as post_tool's gate call); 30 s cap under the 45 s hook timeout
- tools/ghproject.py:335 - `--active` / id parsing: ids not matching `T\d+` silently widen the pull to every ticket -> T049
- tools/ghproject.py:286 - WF_NO_GITHUB WARN is printed at every pull point when a board exists (A5, by design)
