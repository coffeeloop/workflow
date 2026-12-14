---
id: T122
epic: E02
status: done
depends_on: [T121]
ui: false
risk: [io, input]
---
## Goal
One entry point: `wf <verb> [args]` runs `tools/<verb>.py` from the clone it lives in, from any directory, with no
Claude Code and no `CLAUDE_PLUGIN_ROOT`. `wf install` puts it on PATH from a clone (decision 0008 D2, @E02-S1).

## Out of scope
- Switching skills, agents, hooks, ci.yml and pre-push over to `wf <verb>` (T123).
- The `wf run` orchestrator and `wf gen` (T125, T128); they become verbs when their tools exist.
- pip/pyproject packaging and Windows launchers (D1: symlink install only).
- Uninstall: `rm ~/.local/bin/wf` is enough.

## Design input
DESIGN INPUT: D1, D2, D3 asked
- D1 How `wf` is installed from a clone without Claude Code: an executable stdlib-Python launcher `bin/wf` in the repo; `bin/wf install [--prefix DIR]` symlinks it to `~/.local/bin/wf` (or DIR/wf); wf follows the symlink to find its clone's `tools/`. No pip, no copy (user 2026-12-13)
- D2 How verbs map to tool names: hyphenated stems (`wf guard-diff`, `wf run-verb`, `wf ci-gen`, `wf gate`); the underscore spelling (`wf guard_diff`) is accepted as an alias (user 2026-12-13)
- D3 What bare `wf` and an unknown verb do: print one `VERB <name>` line per verb, exit 2; an unknown verb first prints `REASON unknown verb: <name>`; `wf --help` prints the same list with exit 0 (user 2026-12-13)

## Assumptions
- [x] A1 Verbs are every `tools/*.py` except `wflib.py` (a library), found by globbing at run time, so a new tool is a verb with no registry edit. `tools/wfcore/` and `tools/smoke.mjs` are not verbs. `install` is a built-in verb of `wf` itself (no tool is named install).
- [x] A2 Dispatch runs `[sys.executable, <clone>/tools/<stem>.py, *args]` with inherited stdin/stdout/stderr and cwd, no capture, and exits with the tool's return code; the same interpreter that runs `wf` runs the tool (some tools need Python >= 3.11, e.g. ledger.py `datetime.UTC`).
- [x] A3 Root: `Path(__file__).resolve().parent.parent` (the reuse idiom), so a symlinked `wf` finds its clone. No environment variable is read for it.
- [x] A4 `wf install [--prefix DIR]`: target `DIR/wf`, default `~/.local/bin/wf` (`Path.home()`); creates DIR if missing. Prints `WF install: installed <target>` (symlink created to `<clone>/bin/wf`), `WF install: current <target>` (already a symlink resolving to this clone's `bin/wf`, untouched), or `WF install: kept (existing <target>)` (any other entry there, including a dangling symlink, untouched, exit 0). Uses `os.path.lexists` so a dangling link is never followed or written through (lesson from T141). When DIR is not on PATH, one extra line `WARN <DIR> is not on PATH`.
- [x] A5 Listing order: verbs sorted, hyphenated, `install` included; lines `VERB <name>` only (result-line style).
- [x] A6 `bin/wf` is mode 0755 with `#!/usr/bin/env python3` and stdlib only (lesson from T140: S6 executes it directly, so a 0644 launcher fails).
- [x] A7 docs/architecture.md Layers gets one line for `bin/wf` (runs tools as subprocesses, imports nothing from tools/); the plugin-path invariant itself changes in T123. README gets the install line.

## Edge cases
- every tool reachable, same output/exit as direct call, outside the clone, no CLAUDE_* env -> S1
- stdin and cwd passthrough, non-zero exit -> S2
- underscore alias -> S3
- bare `wf`, `wf --help`, unknown verb, `wf wflib` (library not a verb) -> S4
- install fresh / repeat / foreign file / dangling symlink / missing prefix dir -> S5
- installed symlink run from another directory with a minimal PATH -> S6
- verb with path characters (`wf ../x`, `wf wfcore/gitio`) -> S4 (unknown verb; only glob results are verbs)
- concurrent installs -> ruled out: single user, last-writer race only on first install, harmless
- Windows -> out of scope (D1)

## Files
budget: 150
- bin/wf (new)
- README.md (install + usage lines)
- docs/architecture.md (Layers line for bin/wf)

## Reuse
- tools/prepush.py:15 `HERE = Path(__file__).resolve().parent` -> same idiom, `.parent.parent` for the clone root
- tools/prepush.py:29-43 `install()` installed|current|kept shape -> same states; new part is comparing the symlink target, not text
- tools/prepush.py:46 `[sys.executable, HERE / tool, *args]` -> dispatch, but without capture_output (true passthrough)
- tools/ci_gen.py:116 `VENDOR_TOP` -> not applicable (fixed vendor set, not a verb list)
- features/test_T121_pre_push_hook.py:19-80 temp-repo `Repo` fixture -> test pattern

## Dependencies
none

## Scenarios
Scenario: S1 Every tool runs through `wf` outside the clone without Claude Code @E02-S1
  Given an environment with no `CLAUDE_*` variables and cwd a temp directory outside the clone
  When for each `tools/*.py` except `wflib.py`, `bin/wf <stem with _ -> -> --help` and `python3 tools/<stem>.py --help` run the same way
  Then each pair has the same exit code, stdout and stderr
  Fails if: any tool is unreachable (unknown verb, missing launcher), or output/exit differ from the direct call

Scenario: S2 stdin, cwd and exit code pass through
  Given a temp git repo with a bare remote `origin` holding main, cwd that repo
  When `bin/wf prepush origin` runs with empty stdin, and `bin/wf gate T999` runs (no such ticket)
  Then the first prints `PREPUSH: pass` and exits 0; the second exits with the same non-zero code and output as `python3 tools/gate.py T999` in that cwd
  Fails if: wf swallows output, ignores cwd, or always exits 0

Scenario: S3 Underscore spelling is an alias
  Given the clone
  When `bin/wf guard_diff --help` and `bin/wf guard-diff --help` run
  Then both exit 0 with identical stdout
  Fails if: the underscore form is refused or differs

Scenario: S4 Verb listing and unknown verbs
  Given the clone
  When `bin/wf`, `bin/wf --help`, `bin/wf nope`, `bin/wf wflib` and `bin/wf ../tools/gate` run
  Then `bin/wf` prints exactly one `VERB <name>` line per hyphenated tool stem (no `wflib`) plus `VERB install`, sorted, exit 2; `--help` prints the same lines, exit 0; each of the other three prints `REASON unknown verb: <arg>` then the same VERB lines, exit 2, and runs nothing
  Fails if: a verb is missing or `wflib` is listed, the exit codes differ, or a path-like verb runs a tool

Scenario: S5 Install is idempotent and never overwrites
  Given a temp prefix dir that (a) does not exist, (b) already holds our symlink from (a), (c) holds a regular file `wf`, (d) holds a dangling symlink `wf`
  When `bin/wf install --prefix <dir>` runs for each
  Then (a) prints `WF install: installed <dir>/wf`, exit 0, and `<dir>/wf` is a symlink resolving to the clone's `bin/wf`; (b) prints `WF install: current <dir>/wf`, link unchanged; (c) and (d) print `WF install: kept (existing <dir>/wf)`, exit 0, entry byte- and target-identical, nothing created at the dangling target; with `HOME` set to a temp dir and no `--prefix`, the link lands at `$HOME/.local/bin/wf`
  Fails if: an existing entry is replaced or written through, a repeat reports `installed`, or the default location is not `~/.local/bin/wf`

Scenario: S6 The installed link runs tools from its clone @E02-S1
  Given `wf` installed into a temp prefix, cwd a temp git repo outside the clone, PATH = only the prefix dir plus the directory of `sys.executable`, git's directory, no `CLAUDE_*` variables
  When `wf gate --help` runs by name through PATH
  Then it exits 0 with the same stdout as `python3 <clone>/tools/gate.py --help`
  Fails if: the link resolves tools next to the prefix dir, the launcher is not executable, or it needs CLAUDE_PLUGIN_ROOT

## Base validation
TEST SHA: 86ba4b2c3861431f6d0519a05398c9ad657ef5c7
TESTS: features/test_T122_wf_cli.py
RESULT S1: fail   (base; expected: any tool unreachable; observed: bin/wf missing, all 15 tool subtests differ from the direct call)
RESULT S2: fail   (base; expected: wf swallows output/ignores cwd; observed: no launcher, prepush and gate outputs/exit differ from direct)
RESULT S3: fail   (base; expected: underscore form refused; observed: no launcher, exit non-zero)
RESULT S4: fail   (base; expected: listing/exit codes missing; observed: no VERB listing, exit codes not 2/0)
RESULT S5: fail   (base; expected: no install; observed: no symlink created, no WF install line, 4 tests fail)
RESULT S6: fail   (base; expected: launcher not executable/absent; observed: install fails, wf not found on PATH)

## Build notes
Least sure about:
- bin/wf:31 install state strings built with a conditional; check 'kept (existing <t>)' format
- bin/wf:60 tool lookup after verb normalisation (underscore stems only)

## Verify 2026-12-13
RESULT S1: pass
RESULT S2: pass
RESULT S3: pass
RESULT S4: pass
RESULT S5: pass
RESULT S6: pass
GUARD: 0 fail, 0 warn
CHANGED: README.md bin/wf
RUN test: pass
RUN lint: pass
RUN features: pass
SMOKE: not configured (exit 0; no `smoke:` in harness)
CHECKS: sast/boundaries/dupes/mutate all empty in harness, skipped
SECURITY: bin/wf reviewed (risk io,input). Verb must match a tools/*.py stem, so path-like verbs never reach subprocess; subprocess uses an argv list, no shell; install never overwrites existing entries. No concrete issue.
BREAK signal-killed tool exit code: `wf <verb>` where tool dies by SIGTERM -> expected a conventional nonzero code (128+15=143) vs actual 241, because bin/wf:67 passes subprocess's negative returncode (-15) to sys.exit. No real input path (no current tool is signal-killed on a normal run), so no `via`. -> no backlog
HELD 11 (unknown/empty/`--` verbs, path-like verbs, wflib hidden, mixed-case alias, install bad args, install over file/dangling link, repeat install, symlink run from another dir)

## Review
- bin/wf:59 - verb whitelisted against the tools/*.py glob before any path is built; the only guard against `wf ../x` running arbitrary files
- bin/wf:66 - exit code passthrough; a signal-killed tool returns a negative code -> exit 241, not 143 (BREAK above, no backlog row: no real caller)
- bin/wf:39 - install uses lexists so dangling links and foreign files are kept untouched; `current` compares resolved targets
- bin/wf:46 - WARN when the prefix is not on PATH; only printed on a fresh install
- bin/wf:13 - root resolves through the symlink; tools run with the launcher's own interpreter (sys.executable)
- docs/architecture.md - Layers line for bin/wf added; the plugin-path invariant still changes in T123
