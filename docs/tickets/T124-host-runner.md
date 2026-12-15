---
id: T124
epic: E03
status: done
depends_on: [T122]
ui: false
risk: [io, input]
---
## Goal
`wf host-run <role> --task TEXT` runs one role prompt (`agents/<role>.md`) headless on the configured host (`claude -p`
today) with a timeout, and prints only the agent's result lines. It is the single spawn point `wf run` (T125) builds on
(decision 0008 D3, toward @E03-S1).

## Out of scope
- The build -> verify -> break loop, fix rounds, BLOCKED/stuck handling (T125); autorun.py moving onto it (T126).
- Codex (`codex exec`) support (T127): until then `codex` is an unknown host.
- Saving the agent's full transcript to a log file; stderr is discarded (T125 may add a log if needed).
- Prompt source / rendered prompts (T128); roles are read from the clone's `agents/*.md` as they are today.

## Design input
DESIGN INPUT: D1, D2, D3 asked
- D1 Default timeout per call, and what happens when it is hit: 30 min (1800 s), `--timeout SECONDS` overrides; on timeout the process (and its children) is killed and `STOP <role>: timeout (<n>s)` is printed, exit 1 (user 2026-12-14)
- D2 Which output lines are result lines: lines whose first word is ALL-CAPS with 2+ letters (`RESULT S1: pass`, `BREAK ...`, `HELD 3`, `REASON ...`, `FAIL ...`); everything else is dropped (user 2026-12-14)
- D3 Where the host is configured: `host:` key in `.claude/verify-harness.yaml` (default `claude` when absent), `--host` flag overrides; an unknown host prints `STOP <role>: unknown host <h>`, exit 2 (user 2026-12-14)

## Assumptions
- [x] A1 Interface: `tools/host_run.py`, reached as `wf host-run <role> [--task TEXT] [--host H] [--timeout SECONDS] [--permission-mode MODE] [--root DIR]` (T122 D2 hyphenated verb). `--root` defaults to `.`; the agent runs with that cwd. `--permission-mode` defaults to `auto` (same default as autorun.py).
- [x] A2 Role resolution: `<role>` must match `^[a-z][a-z0-9-]*$` and `<clone>/agents/<role>.md` must exist (clone = `Path(__file__).resolve().parent.parent`, never the target repo or `CLAUDE_PLUGIN_ROOT`); otherwise `STOP <role>: unknown role`, exit 2, nothing spawned.
- [x] A3 Prompt: the role file body without its frontmatter, a blank line, then the task text; sent on the agent's stdin (both `claude -p` and, later, `codex exec -` read stdin, so the prompt never goes through argv length limits or the shell).
- [x] A4 Claude command: `["claude", "-p", "--permission-mode", MODE]` plus `["--model", M]` when the role's frontmatter has `model: M`; env inherits os.environ plus `WF_AUTORUN=1` (headless: questions become [CLARIFICATION NEEDED], same as autorun).
- [x] A5 Result line regex (D2): `^[A-Z][A-Z_]+(?=[\s:]|$)` on each stdout line, trailing whitespace stripped, original order kept; nothing else is special-cased (no code-fence handling).
- [x] A6 Exit codes and stop lines, printed after any result lines: agent exit 0 with >= 1 result line -> exit 0, no STOP line; agent exit 0 with no result lines -> `STOP <role>: no result lines`, exit 1; agent exit n != 0 -> result lines, then `STOP <role>: exit <n>`, exit 1; binary not found -> `STOP <role>: no claude binary`, exit 1 (no traceback); timeout -> D1; unknown role/host -> exit 2.
- [x] A7 Timeout kill: the agent starts in its own session (`start_new_session=True`) and the whole process group is killed on timeout, so a grandchild (a test runner the agent started) does not outlive the call.
- [x] A8 `--timeout` must be a positive integer (argparse type like autorun.py `positive`); bad value -> argparse usage error, exit 2.
- [x] A9 The harness `host:` value is read with the existing `wf.harness(root)` (merges `.local.yaml`), from `--root`.

## Edge cases
- prose mixed with result lines, indented caps, lowercase `note:` -> S1
- prompt content, frontmatter stripped, model flag, cwd, WF_AUTORUN -> S2
- hung agent with a child process -> S3 (killed, timeout line); default 1800 -> S3
- harness host absent / `codex` / flag override -> S4
- missing binary, non-zero exit, zero result lines -> S5
- unknown role, path-like role `../x`, missing task -> S6 (task missing: allowed, prompt is the role body only)
- huge output -> ruled out: captured in memory like other tools; agents' replies are short
- concurrent runs -> ruled out: each call is its own process with no shared state

## Files
budget: 150
- tools/host_run.py (new, mode 0755)
- docs/architecture.md (no change expected; host_run imports wflib only)

## Reuse
- tools/autorun.py:80,101-108 `claude -p` cmd, WF_AUTORUN env, OSError -> `no claude binary` -> same shape (tools may not import each other: copy the few lines; sharing them is T126's job when autorun moves onto host-run)
- tools/autorun.py:22 `positive()` argparse type -> same for `--timeout` (copy; shared helper is T078)
- tools/smoke.py:62-63,74,77-78 Popen `start_new_session=True` + `os.killpg` on timeout, ProcessLookupError ignored -> use the pattern for A7
- tools/wfcore/yamlish.py:73 `harness(root)` via wflib -> read `host:` (A9)
- tools/wfcore/ticket.py:20 `read(path)` -> (meta, body) frontmatter split for agents/<role>.md (`model:`), if it handles agent files; else a 3-line split
- tools/gate.py:42 QUIET regex -> not reused (fixed word list; D2 wants any ALL-CAPS word)
- features/test_T055_autorun_clean_stops.py:79,114-120 stub `claude` on PATH, `no_claude_path()` -> test fixture pattern

## Dependencies
none

## Scenarios
Scenario: S1 Only result lines come back @E03-S1
  Given a stub `claude` on PATH that prints prose, `  indented CAPS`, `note: lower`, `RESULT S1: pass`, `HELD 3` and `REASON done` and exits 0
  When `bin/wf host-run builder --task "T999"` runs with no CLAUDE_PLUGIN_ROOT set
  Then stdout is exactly `RESULT S1: pass`, `HELD 3`, `REASON done` in that order, and the exit code is 0
  Fails if: any prose, indented or lowercase line is printed, a result line is missing or reordered, or exit is non-zero

Scenario: S2 The role prompt reaches the host headless
  Given the stub records its argv, stdin, cwd and WF_AUTORUN
  When `bin/wf host-run builder --task "Ticket: docs/tickets/T999-x.md" --root <tmp repo>` runs
  Then the stub's stdin holds agents/builder.md's body without its `---` frontmatter followed by the task text, argv has `-p`, `--permission-mode auto` and `--model sonnet`, cwd is the tmp repo and WF_AUTORUN is `1`
  Fails if: the frontmatter is sent, the task is missing, the prompt goes in argv instead of stdin, the model flag is missing, or cwd/env differ

Scenario: S3 A hung agent is killed at the timeout
  Given a stub that starts a child `sleep` and then sleeps 60 s itself
  When `bin/wf host-run builder --timeout 1` runs
  Then within 10 s it prints `STOP builder: timeout (1s)` and exits 1, and the child sleep process is gone; `bin/wf host-run --help` states the default timeout 1800
  Fails if: the call waits for the stub, prints a traceback, exits 0, leaves the child running, or the default is not 1800

Scenario: S4 The host comes from the harness, the flag wins
  Given a tmp repo whose `.claude/verify-harness.yaml` has `host: codex`
  When `bin/wf host-run builder --root <repo>` runs, then again with `--host claude`, and once in a repo with no `host:` key
  Then the first prints `STOP builder: unknown host codex`, exits 2 and never calls the stub; the second and third run the stub `claude`
  Fails if: the harness host is ignored, the flag doesn't override it, or a missing key doesn't default to claude

Scenario: S5 Agent failures become one STOP line
  Given (a) no `claude` on PATH, (b) a stub printing `RESULT S1: fail` and exiting 3, (c) a stub printing only prose and exiting 0
  When `bin/wf host-run builder` runs in each case
  Then (a) prints `STOP builder: no claude binary`, exit 1; (b) prints `RESULT S1: fail` then `STOP builder: exit 3`, exit 1; (c) prints `STOP builder: no result lines`, exit 1; none prints a traceback
  Fails if: a traceback appears, an exit code is 0, or a STOP line is missing or worded differently

Scenario: S6 Unknown roles never spawn
  Given a stub `claude` that records each call
  When `bin/wf host-run nosuch` and `bin/wf host-run ../agents/builder` run
  Then each prints `STOP <role>: unknown role` and exits 2, and the stub was never called
  Fails if: a call spawns the stub, reads a file outside the clone's agents/, or exits other than 2

## Base validation
TEST SHA: 30278c6c98e6dc41aef8993b340d8d2f5ea2a8f7
TESTS: features/test_T124_host_runner.py
RESULT S1: fail   (base; expected: any prose, indented or lowercase line is printed, a result line is missing/reordered, or exit non-zero; actual: unknown verb host-run)
RESULT S2: fail   (base; expected: frontmatter sent, task missing, prompt in argv, model flag missing, or cwd/env differ; actual: unknown verb host-run)
RESULT S3: fail   (base; expected: waits for stub, traceback, exit 0, child left running, or default not 1800; actual: unknown verb host-run)
RESULT S4: fail   (base; expected: harness host ignored, flag doesn't override, or missing key not defaulting to claude; actual: unknown verb host-run)
RESULT S5: fail   (base; expected: traceback, exit 0, or STOP line missing/different; actual: unknown verb host-run)
RESULT S6: fail   (base; expected: stub spawned, file outside agents/ read, or exit other than 2; actual: unknown verb host-run)

## Build notes
Least sure about:
- tools/host_run.py:68 BrokenPipeError on stdin write is swallowed (agent exited early); result then derives from exit code and stdout.
- tools/host_run.py:60 `wf.read` frontmatter split used for `model:`; body is `.strip()`ed before the task.

## Verify 2026-12-14
RESULT S1: pass
RESULT S2: pass
RESULT S3: pass
RESULT S4: pass
RESULT S5: pass
RESULT S6: pass
GUARD: 0 fail, 0 warn
RUN test: pass
RUN features: pass
RUN lint: pass
typecheck: no `verbs.typecheck` in harness (skipped)
SMOKE: not configured (add `smoke:` to .claude/verify-harness.yaml)
checks: sast/boundaries/dupes/mutate all empty, skipped
Security (risk io,input): no issue. Role validated by regex and agents/ file check, argv list without shell, prompt on stdin, killpg on timeout.
BREAK non-UTF-8 bytes in agent stdout via user command tools/host_run.py:67: claude stub printing b"RESULT ok \xff\xfe\nHELD 1" -> ticket says failures end in one `STOP builder: <reason>` line vs actual UnicodeDecodeError traceback from communicate(), rc 1, no STOP line, and the valid result lines are lost (fix: Popen errors="replace") -> T142
BREAK missing --root dir via user command tools/host_run.py:64: `--root /nonexist` -> a clear STOP reason vs actual `STOP builder: no claude binary`, because the cwd FileNotFoundError is caught as OSError (misleading, minor) -> T143

## Review
- tools/host_run.py:75-76 - BrokenPipeError sets out="" without waiting, so p.returncode can still be None -> `STOP <role>: exit None`; no test reaches this path
- tools/host_run.py:67 - text-mode communicate() decodes strictly; non-UTF-8 agent output tracebacks (BREAK -> T142)
- tools/host_run.py:64-65 - any Popen OSError (bad --root cwd, permission) reported as `no claude binary` (BREAK -> T143)
- tools/host_run.py:73 - after killpg, communicate() waits for pipe EOF; a grandchild that called setsid itself would keep the call hanging past the timeout
- tools/host_run.py:52 - harness `host:` read from the target repo (`--root`), the role file from the clone (A2); trust boundary per architecture.md
