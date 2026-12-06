---
id: T066
epic: -
status: done
depends_on: [T065]
ui: false
risk: [input, io]
---
## Goal
On-demand `/audit` (Opus, user-invoked only): runs `tools/audit.py`, has an `explore` agent survey the hotspots and layer breaches for structural problems the script can't see, ranks every finding P0-P3 by a written rubric with file:line, files P2/P3 straight into the backlog as `(audit <date>)` rows, and proposes P0/P1 in chat one at a time; only approved ones become rows, placed ahead of the other planned rows. User feedback 2026-12-05.

## Out of scope
- Changes to audit.py's metrics or limits (T065; T067/T068 cover its known bugs).
- Running from any hook, pipeline step, /wrap or /autorun (never automatic).
- Fixing the findings; they become backlog rows for /ticket.
- Cross-date dedup in backlog.py (A6).

## Assumptions
- [x] A1 The skill lives at `skills/audit/SKILL.md` with frontmatter `name: audit`, `model: opus`, `disable-model-invocation: true` (same as /roadmap), so only the user's `/audit` starts it; no hook, agent or other skill mentions `audit.py` or `/audit`.
- [x] A2 Step 1 runs `python3 ${CLAUDE_PLUGIN_ROOT}/tools/audit.py .`; exit 2 -> show the `ERROR` line and stop; exit 0 or 1 -> continue with docs/AUDIT.md.
- [x] A3 Step 2 spawns `explore` with the paths only: docs/AUDIT.md, the Hotspots files, the files in `layer`/`duplicate`/`function-size` FINDING lines, docs/architecture.md. It returns problems the script can't see (mixed responsibilities, near-duplicate logic, wrong abstractions), each as `file:line` + one line. Agents get paths and result lines only (architecture invariant).
- [x] A4 Rubric, written in the skill: P0 = causes wrong behaviour or unsafe state now (e.g. a layer breach in a safety path, copies that have already diverged); P1 = blocks or slows planned work (a hotspot or oversize file that planned backlog rows touch); P2 = debt with a concrete, local fix (oversize function, duplicate not yet diverged, layer breach outside safety paths); P3 = cosmetic or speculative. Every finding needs a file:line; a finding without one is dropped.
- [x] A5 Rows go in through backlog.py, never hand-edited: `backlog.py add --source "audit <YYYY-MM-DD>" "<P<n> file:line text>"` -> `| T<nnn> | <slug> | <text> (audit <date>) | - | - | - | - | planned |`. Existing `add <ticket> <text>` is unchanged.
- [x] A6 Dedup: same text and same source again -> the existing id, no new row (same rule as `from T<id>`). Re-audits on another date are deduped by the skill, which skips a finding whose file:line already appears in a planned `(audit` row.
- [x] A7 `--first` inserts the new row directly above the first `planned` row (ahead of the other planned rows, after done/dropped ones); with no planned row it appends at the end like plain add. Ids are never renumbered (next free id as today).
- [x] A8 Blank `--source` (empty or whitespace) or a source containing `|` -> `REASON source must be non-blank text without |` exit 1, no write. `--source` with two positionals (ticket and text) -> argparse usage error, exit 2, no write.
- [x] A9 P0/P1: one question at a time in chat with the finding and its file:line; approved -> `add --first`; declined -> nothing written. Headless (`WF_AUTORUN=1`) is not a case: /audit is user-invoked only.
- [x] A10 End: commit `docs/AUDIT.md` and `docs/backlog.md` as `docs: audit <date>` on the current branch, print the new row ids per priority. AUDIT.md is the record STATUS.md said T066 would own.
- [x] A11 README gets a short `/audit` section and `tools/audit.py` in its tools table (users find commands there).

## Edge cases
- blank / `|` source -> S4
- same finding filed twice -> S2
- `--first` with no planned rows -> S3 (appends)
- `--first` when done rows sit below planned ones -> S3 (goes above the first planned, not the end)
- ticket + text + --source together (malformed) -> S4
- audit.py exit 2 (not a git repo) -> skill stops (A2); prose, covered by S5's step check
- finding without file:line -> dropped by rubric (A4); prose
- concurrent /audit runs -> out of scope: single-user, on demand
- automatic invocation -> S5 (no other file mentions it)

## Files
budget: 160
- tools/backlog.py
- skills/audit/SKILL.md
- README.md

## Reuse
- tools/backlog.py:32 `add()` -> extend with source + first; keep dedup and next-id logic
- tools/backlog.py:24 `slug()` -> use for the row slug
- tools/wflib.py `table()` -> row/status parsing for finding the first planned row (already used by merge/review)
- skills/roadmap/SKILL.md frontmatter (`model: opus`, `disable-model-invocation: true`) -> same shape
- tools/audit.py (T065) FINDING lines + docs/AUDIT.md Hotspots -> skill input, no new parsing tool
- agents/explore.md -> the survey agent; no new agent

## Dependencies
none

## Scenarios
Scenario: S1 Add an audit row
  Given a backlog with done row T001 and planned row T002
  When `backlog.py add --source "audit 2026-12-05" "P2 tools/x.py:10 split parse()"` runs
  Then stdout is `BACKLOG T003: P2 tools/x.py:10 split parse()`, exit 0, and the last table row is `| T003 | p2-tools-x-py | P2 tools/x.py:10 split parse() (audit 2026-12-05) | - | - | - | - | planned |`
  Fails if: the command is refused, the goal carries `(from ...)` or no `(audit 2026-12-05)`, or the row is not appended

Scenario: S2 Same audit finding twice
  Given S1's row T003 exists
  When the same add command runs again
  Then stdout is `BACKLOG T003: ...`, exit 0, and the backlog has exactly one row with that goal
  Fails if: a second row (T004) is written

Scenario: S3 --first places the row ahead of planned rows
  Given rows T001 done, T002 planned, T003 planned, T004 done in that order
  When `backlog.py add --source "audit 2026-12-05" --first "P1 tools/y.py:5 fix layer breach"` runs
  Then the new row T005 sits directly above T002 and below T001, T002-T004 keep their ids and order; and in a backlog with no planned rows the same command appends the row at the end
  Fails if: the row is appended after T004 when planned rows exist, any existing row is renumbered or reordered, or the no-planned case fails

Scenario: S4 Malformed source refused
  Given a backlog with one planned row
  When add runs with `--source "  "`, with `--source "a|b"`, or with `--source "audit 2026-12-05"` plus two positionals
  Then the first two print `REASON source must be non-blank text without |` and exit 1, the third exits 2 with a usage error, and docs/backlog.md is byte-identical in all three
  Fails if: any of them writes a row or exits 0

Scenario: S5 /audit skill is Opus, user-invoked only
  Given the plugin tree
  When skills/audit/SKILL.md is read
  Then its frontmatter has `name: audit`, `model: opus`, `disable-model-invocation: true`; its body runs `${CLAUDE_PLUGIN_ROOT}/tools/audit.py`, spawns `explore`, defines each of P0, P1, P2, P3, files P2/P3 with `backlog.py add --source "audit` and approved P0/P1 with `--first`; and no file under hooks/, agents/ or another skills/ dir mentions `audit.py` or `/audit`
  Fails if: the skill is missing, can be model-invoked, lacks a rubric level or either backlog command, or anything else invokes the audit

Scenario: S6 README documents /audit
  Given README.md
  When it is read
  Then it has a `/audit` section saying it runs on demand only, and its tools table lists `tools/audit.py`
  Fails if: either is missing

## Base validation
TEST SHA: 96e764aa1a2faaf51a4362ff3ec125bb04e9db18
TESTS: features/test_T066_audit_skill.py
RESULT S1: fail   (base; add rejects --source, argparse exit 2; expected: command refused)
RESULT S2: fail   (base; add rejects --source; expected: no dedup possible since add refused)
RESULT S3: fail   (base; --source/--first rejected; expected: row not placed)
RESULT S4: fail   (base; exit 2 instead of REASON/exit 1; expected: malformed source not refused with REASON)
RESULT S5: fail   (base; skills/audit/SKILL.md missing; expected: skill missing. The "nothing else mentions audit" sub-test passes on base by design, as a guard)
RESULT S6: fail   (base; no /audit section in README; expected: section missing)

## Build notes
Least sure about:
- tools/backlog.py:55 `--first` planned-row detection reads the last cell as status
- tools/backlog.py:40 goal suffix is `(audit <date>)` via the source string, `(from T..)` otherwise

## Verify 2026-12-05
RESULT S1: pass
RESULT S2: pass
RESULT S3: pass
RESULT S4: pass
RESULT S5: pass
RESULT S6: pass
GUARD: 0 fail, 0 warn
CHANGED: README.md skills/audit/SKILL.md tools/backlog.py
RUN test: pass
Feature tests (unittest discover features): 209 tests OK
Lint (uvx ruff check features/ tools/): All checks passed!
SMOKE: not configured (add `smoke:` to .claude/verify-harness.yaml)
Checks (sast/boundaries/dupes/mutate): all empty in harness, skipped
Security (risk input, io): source is whitespace-normalised, `|` rejected, text pipes escaped; no concrete issue.
BREAK blank finding text: `add --source "audit d" ""` -> refusal (a row needs a goal) vs actual: writes `| T<n> | finding |  (audit d) | ... | planned |`, exit 0 (tools/backlog.py add; A8 covers blank source only) -> T069
BREAK source with parentheses: `--source "x) (from T001"` -> refusal or a goal ending in one `(audit ...)` vs actual: goal `... (x) (from T001)`, read as from T001 by `backlog.py review` and the from-T dedup (tools/backlog.py add) -> T070

## Review
- tools/backlog.py:51 - `--first` reads the last cell as status; a later approved P0/P1 lands above an earlier one (reverse approval order), untested
- tools/backlog.py:43 - source text goes into the goal unchecked except `|`; parentheses can fake `(from T<id>)` -> T070
- tools/backlog.py:137 - blank finding text still writes a row -> T069
- tools/backlog.py:143 - plain `add <ticket> <text>` path unchanged; `--first` without `--source` is a usage error
- skills/audit/SKILL.md:20 - skill commits on the current branch; on main it rides along with the next ticket's PR
