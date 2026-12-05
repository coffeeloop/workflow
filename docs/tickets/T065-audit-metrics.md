---
id: T065
epic: -
status: done
depends_on: []
ui: false
risk: [io, input]
---
## Goal
`python3 tools/audit.py <root>` measures a repo's code structure in any language with the standard library only: oversize files and functions, duplicated line windows, imports that break the layer rules in `docs/architecture.md`, hotspots (git churn x size), test:src ratio, and any configured harness `checks` scanners. It prints one `FINDING <metric> <file:line> <value>` line per breach and writes `docs/AUDIT.md` with every metric and its change since the last audit. Input for /audit (T066). User feedback 2026-12-05.

## Out of scope
- The /audit skill, ranking, explore survey, backlog rows (T066).
- Configurable limits (fixed defaults, A3); per-language parsers (A4, A6 are heuristics by design).
- Running automatically from any hook or pipeline step.
- Untracked files (A2).

## Assumptions
- [x] A1 CLI shape follows the other tools: `audit.py <root>`; exit 0 = audit written and no FINDING, exit 1 = audit written with at least one FINDING, exit 2 = `ERROR <reason>` on stderr and nothing written (root missing or not a git work tree).
- [x] A2 Files measured = `git ls-files` (tracked only) whose extension is a code extension (py js mjs cjs ts tsx jsx go rs java kt rb php c h cc cpp hpp cs swift scala sh). Docs, lockfiles, json/yaml, generated output are skipped by that list; `.gitignore`d build output is never tracked.
- [x] A3 Fixed limits: file > 400 lines -> `FINDING file-size <path>:1 <lines>`; function > 60 lines -> `FINDING function-size <path>:<def line> <lines>`; exactly at the limit is not a breach.
- [x] A4 A function starts at a line matching `def|function|func|fn <name>` (optionally after `async`/`export`/`pub`/`static` etc.) and ends before the next non-blank line indented at or left of its start line; a closing brace at the start indent belongs to the function. Indentation-based so it works across Python, JS/TS, Go, Rust without parsers.
- [x] A5 Duplicates: windows of 6 consecutive non-blank lines, compared after stripping whitespace, skipping windows whose lines are all shorter than 4 chars (braces). Each repeated window reports once at its later occurrence: `FINDING duplicate <path>:<line> <first path:line>`; overlapping windows of one copied block collapse to a single finding.
- [x] A6 Layer rules live in a fenced ```` ```layers ```` block in `docs/architecture.md`, one rule per line: `<glob> -> <glob>, <glob>` (allowed repo-internal imports; empty right side = none). A file importing a repo file not allowed for the first glob it matches -> `FINDING layer <path>:<line> <imported path>`. "Imports" = a line starting with `import`, `from`, `require`, `#include`, `use` or containing `require(`/`import(` that names another tracked file's stem as a whole word. Files no rule matches are unrestricted. No block -> layers shown as `not configured` in AUDIT.md, no layer findings. This repo's architecture.md gets the block encoding its existing Layers bullets.
- [x] A7 Hotspot score = commits touching the file (`git log --format= --name-only`) x its lines; AUDIT.md lists the top 10. Hotspots and test:src ratio are informational (no limit), so they print no FINDING lines.
- [x] A8 Test files = basename `test_*`, `*_test.*`, `*.test.*`, `*.spec.*`, or a path segment `test`, `tests`, `__tests__`, `spec`; ratio = test lines / non-test lines, 2 decimals; `n/a` when there are no non-test lines.
- [x] A9 Harness checks: each non-empty `checks.<name>` in `.claude/verify-harness.yaml` runs with `{files}` = all measured non-test files (shell-quoted); a non-zero exit -> `FINDING check:<name> - exit <n>` and the last 20 output lines in AUDIT.md. Empty/missing checks are skipped and listed as `skipped`. Same trust level as the verifier, which already runs these commands.
- [x] A10 AUDIT.md has a `## Metrics` table `| Metric | Value | Change |`; Change is the numeric difference from the same row of the previous `docs/AUDIT.md` (`+3`, `-1`, `0`), or `new` when there is no previous value. Metrics rows: files, lines, file-size, function-size, duplicate, layer, check failures, test:src. Below it: `## Findings` (the FINDING lines), `## Hotspots`, `## Checks`. The file is overwritten each run; git history keeps older audits.

## Edge cases
- file exactly at 400 / function exactly at 60 lines -> S1, S2 (not flagged)
- function in a brace language (JS) -> S2
- 5-line repeat (below window) -> S3 (not flagged)
- duplicate inside one file -> S3 covers cross-file; same-file uses the same window map, ruled in by A5
- allowed import vs forbidden import; no layers block -> S4
- empty check command -> S6 (skipped); failing check -> S6
- first audit vs second audit -> S7
- root missing / not a git repo -> S8; clean repo -> S8 (exit 0, no FINDING)
- no tracked code files -> ratio `n/a`, counts 0 (A8), covered by S8's clean fixture shape
- malformed layers line (no `->`) -> ignored; out of scope for a scenario: hand-written by the repo owner
- concurrent runs -> out of scope: on-demand single user tool
- binary or undecodable file with a code extension -> read with errors="replace"; not a scenario

## Files
budget: 300
- tools/audit.py
- docs/architecture.md

## Reuse
- tools/wflib.py:451 `git_out()` -> use for ls-files, log, rev-parse
- tools/wflib.py:410 `harness()` (merges .local.yaml) -> use for `checks`
- tools/wflib.py:127 `CELL_SPLIT` -> use to split the previous AUDIT.md Metrics rows; `table()` (wflib.py:508) is hard-wired to backlog.md, not reusable
- tools/run_verb.py:43 shell=True, cwd=root, captured run -> same pattern for checks; `{files}` expansion exists only as verifier prose (agents/verifier.md:14), so audit.py adds it
- tools/run_verb.py:21-22 sys.path insert + `import wflib as wf` -> CLI shape
- features/test_T014_window_arg.py:22-25 subprocess-on-temp-repo -> test pattern
- none found for duplicate windows, function length, line counting (searched tools/)

## Dependencies
none

## Scenarios
Scenario: S1 Oversize file
  Given a git repo with a tracked 401-line `big.py` and a 400-line `ok.py`
  When `audit.py <root>` runs
  Then stdout has `FINDING file-size big.py:1 401`, no file-size finding for ok.py, and exit is 1
  Fails if: no file-size finding for big.py, or ok.py (at the limit) is flagged

Scenario: S2 Oversize function, Python and JS
  Given a tracked `a.py` whose `def long_one` starting at line 3 spans 61 lines and a `def short_one` spanning 60, and a tracked `b.js` with `function big()` at line 1 spanning 61 lines including its closing brace
  When `audit.py <root>` runs
  Then stdout has `FINDING function-size a.py:3 61` and `FINDING function-size b.js:1 61`, and none for short_one
  Fails if: either long function is missed, or the 60-line function is flagged

Scenario: S3 Duplicated window across files
  Given `x.py` and `y.py` that share the same 6 consecutive non-blank lines (x at line 1, y at line 10), and `z.py` that shares only 5 lines with x
  When `audit.py <root>` runs
  Then stdout has exactly one duplicate finding for that block, `FINDING duplicate y.py:10 x.py:1`, and none naming z.py
  Fails if: the 6-line copy is not reported, it is reported more than once, or the 5-line repeat is reported

Scenario: S4 Layer breach
  Given `docs/architecture.md` with a layers block `hooks/*.py -> tools/lib.py` and `tools/*.py -> tools/lib.py`, `hooks/h.py` importing `lib` (line 1) and `cli` (line 2), and `tools/cli.py` importing `lib`
  When `audit.py <root>` runs
  Then stdout has `FINDING layer hooks/h.py:2 tools/cli.py` and no other layer finding; and in a second repo without a layers block, no layer finding is printed and AUDIT.md shows layers as `not configured`
  Fails if: the forbidden import is missed, an allowed import is flagged, or a repo without the block gets layer findings

Scenario: S5 Hotspots and test:src ratio
  Given a repo where `hot.py` (50 lines) was changed in 3 commits and `cold.py` (50 lines) in 1, plus `tests/test_hot.py` of 25 lines
  When `audit.py <root>` runs
  Then `docs/AUDIT.md` lists `hot.py` above `cold.py` under `## Hotspots`, and the Metrics row `test:src` has value `0.25`
  Fails if: hotspots are missing or ordered by size alone, or the ratio is wrong or counts test lines as src

Scenario: S6 Harness checks
  Given `.claude/verify-harness.yaml` with `checks: {dupes: "false", sast: ""}`
  When `audit.py <root>` runs
  Then stdout has `FINDING check:dupes - exit 1`, AUDIT.md `## Checks` lists dupes as failed and sast as skipped, and there is no finding for sast
  Fails if: the failing check prints no finding, or the empty check is run or reported as failed

Scenario: S7 Change since last audit
  Given a repo audited once (AUDIT.md committed with 1 file-size finding), then a second 401-line tracked file added
  When `audit.py <root>` runs again
  Then the Metrics row for file-size shows value `2` and change `+1`; on the first run the same row showed change `new`
  Fails if: change is missing, wrong, or the first run shows a number instead of `new`

Scenario: S8 Errors and clean repo
  Given a nonexistent path, a plain directory that is not a git repo, and a git repo with one small tracked file and no problems
  When `audit.py` runs on each
  Then the first two exit 2 with one `ERROR` line on stderr and no AUDIT.md written; the clean repo exits 0, prints no FINDING line, and writes `docs/AUDIT.md`
  Fails if: an error case exits 0/1, writes a file, or the clean repo prints a FINDING or exits non-zero

## Base validation
TEST SHA: 28aa3e784ce5b50aa11f09f1d650999a0281d30a
TESTS: features/test_T065_audit_metrics.py
RESULT S1: fail   (base; tools/audit.py missing, no file-size finding for big.py)
RESULT S2: fail   (base; no function-size findings)
RESULT S3: fail   (base; 6-line copy not reported)
RESULT S4: fail   (base; forbidden import not reported)
RESULT S5: fail   (base; no AUDIT.md / hotspots / ratio)
RESULT S6: fail   (base; failing check prints no finding)
RESULT S7: fail   (base; no AUDIT.md, no change column)
RESULT S8: fail   (base; no ERROR line on stderr, clean repo writes nothing)

## Build notes
Least sure about:
- tools/audit.py:44 function_sizes: indentation heuristic (brace-line inclusion, nested defs) on real code
- tools/audit.py:63 duplicates: overlap-collapse logic for copied blocks
- tools/audit.py:112 layer_findings: stem word match may false-positive on common words

## Verify 2026-12-05
RESULT S1: pass
RESULT S2: pass
RESULT S3: pass
RESULT S4: pass
RESULT S5: pass
RESULT S6: pass
RESULT S7: pass
RESULT S8: pass
GUARD: 0 fail, 1 warn
WARN .claude/github-project.json: not in ## Files
RUN test: pass (72 tests, tests/)
features: 201 tests OK (unittest discover -s features)
RUN lint: pass
ruff check features/ tools/: All checks passed!
SMOKE: not configured (exit 2 fine)
checks (sast, boundaries, dupes, mutate): all empty, skipped
Security: no concrete issue; check commands shell-quoted via shlex (audit.py:124). NOTE: tracked symlinks are read as files (not exploitable beyond local read).
BREAK line counting: str.splitlines() also splits on \x0c etc.; 400-line file with a form feed flagged as 401 (tools/audit.py) -> T067
BREAK change column: previous_metrics() reads `|` lines from the check-output block too, so Change is wrong (tools/audit.py:136) -> T068

## Review
- tools/audit.py:121 - runs harness `checks` with shell=True on all tracked code files (risk: io/input); {files} shlex-quoted
- tools/audit.py:136 - previous_metrics() parses any `|` line in AUDIT.md, not only the Metrics table (T068)
- tools/audit.py:43 - function_sizes() indent/brace heuristic; builder least sure; only Python/JS reached by tests
- tools/audit.py:102 - layer_findings() stem word match can flag non-import mentions (A6 heuristic)
- tools/audit.py:63 - duplicates() overlap collapse; builder least sure
- docs/architecture.md - new `layers` block must match the prose Layers bullets above it
