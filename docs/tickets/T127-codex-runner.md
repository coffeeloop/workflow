---
id: T127
epic: E03
status: done
depends_on: [T124]
ui: false
risk: [io, input]
---
## Goal
`wf host-run <role> --host codex` (or `host: codex` in the harness) runs the role prompt headless through `codex exec`
and prints only the result lines of the agent's last message, with the same STOP lines and exit codes as the claude
host. Proven with a stub `codex` binary; toward @E03-S2 (decision 0008 D3).

## Out of scope
- `wf run --host codex` end to end in a scratch repo, CI gate, merge (T131); AGENTS.md / prompt source (T128-T130).
- Per-role model choice for Codex (T128 prompt source); Codex ledger/retro (E05).
- The separate hand-written Codex plugin in `~/Projects/workflow/codex`: unrelated; 0008 stands (D1).
- Known claude-host bugs T142 (non-UTF-8 stdout), T143 (missing --root dir): not fixed here.

## Design input
DESIGN INPUT: D1, D2, D3 asked
- D1 Does T127 still go ahead now that a separate hand-written Codex plugin exists in ~/Projects/workflow/codex?: yes, proceed as roadmapped; that plugin is a separate experiment, 0008 and T127-T132 stand (user 2026-12-18)
- D2 How much may a headless `codex exec` agent do?: full access, `--dangerously-bypass-approvals-and-sandbox` (no sandbox, no prompts; enforcement stays in git/CI per 0008 D1) (user 2026-12-18)
- D3 Which model does `codex exec` get for a role?: none passed; Codex uses its own configured default (no `-m`); per-host model choice comes with the prompt source (T128) (user 2026-12-18)

## Assumptions
- [x] A1 Hosts: `HOSTS = ("claude", "codex")`; selection unchanged from T124 D3 (`--host` wins over harness `host:`, default claude); any other name -> `STOP <role>: unknown host <h>`, exit 2, nothing spawned.
- [x] A2 Codex command: `["codex", "exec", "--dangerously-bypass-approvals-and-sandbox", "-o", <file>, "-"]`; prompt (role body without frontmatter, blank line, task; same as T124 A3) on stdin; cwd = `--root`; env = os.environ + `WF_AUTORUN=1`. No `-m`/`--model` (D3), no `--permission-mode` (Claude-only; the flag is accepted and ignored for codex).
- [x] A3 Result source: the agent's last message, written by codex to the `-o` file; codex stdout and stderr are discarded (progress output can contain ALL-CAPS lines like test `FAIL` that are not results). Same regex as T124 A5 on that file's lines.
- [x] A4 The `-o` file is a fresh temp file outside the repo (`tempfile`), removed after the call in every outcome (ok, exit n, timeout); read with `errors="replace"`. Missing or empty file -> no result lines.
- [x] A5 Failures mirror T124 A6: binary not found -> `STOP <role>: no codex binary`, exit 1; exit n != 0 -> result lines then `STOP <role>: exit <n>`, exit 1; exit 0 with no result lines -> `STOP <role>: no result lines`, exit 1; timeout -> process group killed, `STOP <role>: timeout (<n>s)`, exit 1. No traceback.
- [x] A6 The claude host's behaviour is unchanged (T124 tests stay green).
- [x] A7 T124's test pinned `host: codex` as unknown; it is amended in the base-validation commit to use another unknown name (`gemini`) and listed in TESTS (precedent T126 A14). No other assertion of it changes.
- [x] A8 `wf run`/autorun pass `--host` through unchanged (tools/run.py:41-43, tools/autorun.py:175): no change there.

## Edge cases
- argv shape, no model, stdin prompt, cwd, WF_AUTORUN -> S1
- ALL-CAPS noise on codex stdout, result lines only in last message -> S2
- missing binary, non-zero exit, empty/missing last-message file -> S3
- temp file left behind / written into the repo -> S3 (none in repo, removed)
- hung codex with a child -> S4
- harness host codex, flag override both ways, unknown host -> S5
- non-UTF-8 in last message -> A4 (errors=replace); not a separate scenario, same class as T142
- concurrent runs -> ruled out: each call has its own temp file and process

## Files
budget: 120
- tools/host_run.py
- features/test_T127_codex_runner.py (base-validator)
- features/test_T124_host_runner.py (base-validator, A7)

## Reuse
- tools/host_run.py:52-83 host selection, Popen with start_new_session, killpg timeout, RESULT filter, STOP lines -> extend for codex, don't duplicate
- tools/autorun.py:55-58 `tempfile.TemporaryDirectory()` context manager -> pattern for the `-o` file (A4)
- features/test_T124_host_runner.py:15-88 FAKE_CLAUDE stub (calls.log argv/stdin/cwd/env, mode file), setUp/run_wf -> fixture pattern for a fake `codex` that writes its `-o` target
- no shared host list elsewhere: tools/run.py, tools/autorun.py, skills/autorun pass `--host` through unchecked

## Dependencies
none

## Scenarios
Scenario: S1 The role prompt reaches codex exec headless @E03-S2
  Given a stub `codex` on PATH that records argv, stdin, cwd and WF_AUTORUN, and a tmp repo whose harness has `host: codex`
  When `bin/wf host-run builder --task "Ticket: docs/tickets/T999-x.md" --root <repo>` runs
  Then the stub's argv starts with `exec`, contains `--dangerously-bypass-approvals-and-sandbox` and `-o <path>`, ends with `-`, and has no `-m`, `--model` or `--permission-mode`; stdin holds agents/builder.md's body without its frontmatter followed by the task; cwd is the repo; WF_AUTORUN is `1`
  Fails if: claude is spawned, the prompt goes in argv, the frontmatter is sent, the task is missing, a model or permission flag is passed, the bypass flag or `-o` is missing, or cwd/env differ

Scenario: S2 Only result lines of the last message come back @E03-S2
  Given a stub `codex` that prints `FAIL progress` and `RESULT S9: fake` to stdout, and writes prose, `  INDENTED CAPS`, `note: lower`, `RESULT S1: pass`, `HELD 3`, `REASON done` to its `-o` file, exit 0
  When `bin/wf host-run builder --host codex` runs
  Then stdout is exactly `RESULT S1: pass`, `HELD 3`, `REASON done` in that order, exit 0
  Fails if: any stdout line of codex, prose, indented or lowercase line is printed, a result line is missing or reordered, or exit is non-zero

Scenario: S3 Codex failures become one STOP line, no file left behind
  Given (a) no `codex` on PATH, (b) a stub writing `RESULT S1: fail` to `-o` and exiting 3, (c) a stub that writes no `-o` file and exits 0, (d) a stub writing only prose to `-o`, exit 0
  When `bin/wf host-run builder --host codex --root <repo>` runs in each case
  Then (a) prints `STOP builder: no codex binary`, exit 1; (b) `RESULT S1: fail` then `STOP builder: exit 3`, exit 1; (c) and (d) `STOP builder: no result lines`, exit 1; no traceback; after each call the `-o` path the stub saw no longer exists and lies outside the repo
  Fails if: a traceback appears, an exit is 0, a STOP line is missing or worded differently, or the `-o` file is left behind or inside the repo

Scenario: S4 A hung codex is killed at the timeout
  Given a stub `codex` that starts a child `sleep` and then sleeps 60 s
  When `bin/wf host-run builder --host codex --timeout 1` runs
  Then within 10 s it prints `STOP builder: timeout (1s)`, exits 1, the child is gone and the `-o` file is removed
  Fails if: the call waits for the stub, exits 0, prints a traceback, leaves the child running or the temp file behind

Scenario: S5 Host choice between claude and codex
  Given stubs `claude` and `codex` on PATH that each record their calls
  When host-run runs (a) in a repo with harness `host: codex`, (b) same repo with `--host claude`, (c) a repo without `host:` and `--host codex`, (d) with `--host gemini`
  Then (a) and (c) call only codex, (b) calls only claude, (d) prints `STOP builder: unknown host gemini`, exit 2, calls neither; T124's tests still pass
  Fails if: the wrong stub is called, both are called, the flag doesn't override the harness, codex is refused, or an unknown host spawns anything

## Base validation
TEST SHA: a0f48ce1c3eeed9318bfea2d3bd2a125a5c8530b
TESTS: features/test_T127_codex_runner.py features/test_T124_host_runner.py
RESULT S1: fail   (base; host codex refused: "STOP builder: unknown host codex", exit 2, nothing spawned; expected: claude/no codex exec spawned)
RESULT S2: fail   (base; stdout is "STOP builder: unknown host codex" instead of the last-message result lines)
RESULT S3: fail   (base; (a) gives "unknown host codex" instead of "no codex binary"; expected STOP wording absent)
RESULT S4: fail   (base; "unknown host codex" instead of "timeout (1s)"; codex never spawned)
RESULT S5: fail   (base; codex refused as unknown host, exit 2, instead of calling only codex)
T124 amended per A7 (S4 case uses gemini): passes on base.
TEST SHA: 11ddb0614736f477e83b0fbd76706f0aa35cf538
TESTS: features/test_T127_codex_runner.py features/test_T124_host_runner.py
Review fix: the stub `claude` wrote nothing without `-o`, so S5(b) could never pass; it now replies on stdout. Checked against a throwaway codex branch in host_run.py: S1, S2, S4, S5 pass, S3 catches a missing `-o` file (reverted).
RESULT S1: fail   (base; "STOP builder: unknown host codex", exit 2, codex never spawned)
RESULT S2: fail   (base; stdout is "STOP builder: unknown host codex", not the last-message result lines)
RESULT S3: fail   (base; (a) "unknown host codex" instead of "no codex binary")
RESULT S4: fail   (base; "unknown host codex" instead of "timeout (1s)")
RESULT S5: fail   (base; codex refused as unknown host, exit 2)

## Build notes
Least sure about:
- tools/host_run.py:60-88 claude and codex share one Popen path; codex result text is read from the temp file after the with-block start, inside it, so cleanup covers every return.

## Verify 2026-12-18
GUARD: 0 fail, 0 warn
CHANGED: tools/host_run.py
RESULT S1: pass
RESULT S2: pass
RESULT S3: pass
RESULT S4: pass
RESULT S5: pass
RUN test: pass
RUN lint: pass
RUN features: pass
typecheck/e2e: not in harness
SMOKE: not configured (exit 2)
Checks: sast/boundaries/dupes/mutate not configured.
Security (risk io,input): no argv/shell injection (list argv, prompt on stdin); -o file in a fresh TemporaryDirectory outside repo, removed on every return; bypass flag is user decision D2. No findings.
BREAK unicode line separator in last message: codex -o file containing "see below<U+2028>FAKE CAPS line" -> expected only lines starting a real line to count (prose line not printed) vs actual "FAKE CAPS line" printed as a result line (tools/host_run.py uses str.splitlines(), which also splits on U+2028, \x0b, \x0c, \x1c-\x1e, \x85). It is the same class as the claude host, with no concrete caller path, so it stays in Verify. -> no backlog

## Review
- tools/host_run.py:62 - codex runs with `--dangerously-bypass-approvals-and-sandbox` (D2): no sandbox; the guarantee is git/CI per 0008 D1
- tools/host_run.py:83-84 - codex result read from the -o file only; codex stdout still piped into memory and dropped (huge progress output is held in RAM)
- tools/host_run.py:85 - `splitlines()` splits on U+2028 etc., so a mid-line separator can forge a result line (BREAK, no backlog row: no concrete caller)
- tools/host_run.py:70-71 - any Popen OSError still reads `no <host> binary` (T143 class, now for codex too)
- No live `codex exec` run yet: argv shape checked against codex-cli 0.177.4 `--help` only; T131 runs it for real
