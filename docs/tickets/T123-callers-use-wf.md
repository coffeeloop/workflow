---
id: T123
epic: E02
status: done
depends_on: [T122]
ui: false
risk: [io]
---
## Goal
Skills, agents and hooks run every workflow tool through the one entry point `bin/wf <verb>` instead of
`${CLAUDE_PLUGIN_ROOT}/tools/<x>.py`. A check in the features suite (run by CI) fails on any leftover
`CLAUDE_PLUGIN_ROOT}/tools` in skills/, agents/ or hooks/, and the architecture.md plugin-path rule says so
(decision 0008 D2 and exit criterion E3, @E02-S1).

## Out of scope
- ci.yml and the pre-push hook. They keep running vendored copies (`python3 .claude/wf/<tool>.py`, or `tools/` in this repo). They already have no `${CLAUDE_PLUGIN_ROOT}` and run without Claude or `wf` (D2).
- `${CLAUDE_PLUGIN_ROOT}/templates/...` and `${CLAUDE_PLUGIN_ROOT}/skills/build/security.md` references. They are data files, not tools.
- Rendering bare `wf <verb>` for other hosts. That is E04's adapter (T128+).
- Library imports of tools/ from hooks (`sys.path.insert(... "tools")`, `import wflib`). The architecture layers allow these.
- docs/STATUS.md, backlog.md, decisions/, older tickets: historical text, not callers.

## Design input
DESIGN INPUT: D1, D2, D3 asked
- D1 How a Claude session reaches wf: skills and agents write `${CLAUDE_PLUGIN_ROOT}/bin/wf <verb>`. This needs no install step and meets 0008 E3. E04's Codex adapter renders bare `wf` (user 2026-12-13)
- D2 ci.yml and pre-push: keep them vendored as they are and drop them from T123's scope (user 2026-12-13)
- D3 The four done tickets' tests that assert the old skill text (T054, T066, T110, T111): the base-validator amends them to the new `bin/wf <verb>` form in T123's own test commit, before its TEST SHA. Done tickets are not in the hook lock set (`LOCKED = {building, verifying, stuck}`) (user 2026-12-13)

## Assumptions
- [x] A1 Skills use the canonical hyphenated verb (T122 D2): `render-status`, `guard-diff`, `run-verb`, `ci-gen`, `ci-wait`, `ci-protect`. They never use the underscore alias. Everything after the verb keeps its exact current arguments, for example `${CLAUDE_PLUGIN_ROOT}/bin/wf ci-gen --vendor`.
- [x] A2 Skills call `${CLAUDE_PLUGIN_ROOT}/bin/wf` directly, with no leading `python3`. bin/wf is 0755 with `#!/usr/bin/env python3` (T122 A6), and hooks.json already relies on exec bits (`hooks/*.sh`).
- [x] A3 Hooks spawn tools as `[sys.executable, <plugin root>/bin/wf, <verb>, ...]`, where the root is `Path(__file__).resolve().parent.parent`. That uses the same interpreter as the hook, needs no exec bit, and reads no env var. Three call sites: hooks/pre_tool.py:246 (ledger), hooks/session_start.py:22 (ghproject), hooks/post_tool.py:144 (gate). Timeouts, capture and arguments stay unchanged.
- [x] A4 "The check" is a features test (`features/test_T123_*.py`), so it runs in CI through the `features` verb and in every local suite run. No new tool is needed; audit.py checks a different thing (src import layers).
- [x] A5 The amended done-ticket tests keep their intent and only change the expected call text. T054 expects `${CLAUDE_PLUGIN_ROOT}/bin/wf autorun`. T066 expects `${CLAUDE_PLUGIN_ROOT}/bin/wf audit`. T110 finds its line by `ci-gen --vendor` and expects `${CLAUDE_PLUGIN_ROOT}/bin/wf ci-gen --vendor`. T111 finds by `ci-protect` and expects `${CLAUDE_PLUGIN_ROOT}/bin/wf ci-protect --apply`, and its `ci_gen.py --vendor` finder becomes `ci-gen --vendor`. No assertion is removed.
- [x] A6 docs/architecture.md: the Layers line for skills/agents says they call tools by `${CLAUDE_PLUGIN_ROOT}/bin/wf <verb>`. The plugin-path invariant adds that tools are reached only through `bin/wf`, never by a `tools/` path. Hooks may still import tools/wflib.py.
- [x] A7 agents/*.md call no tool today (verifier.md only names security.md), so agents/ changes only if a call turns up. The check still covers agents/.

## Edge cases
- leftover `CLAUDE_PLUGIN_ROOT}/tools` in any skill, agent, hook or hooks.json -> S1
- a skill names a verb wf doesn't have, an underscore spelling, or loses one of its tool calls in the rewrite -> S2
- a hook still spawns `tools/<x>.py` by path, including via `with_name("<x>.py")` -> S3
- architecture.md keeps the old rule -> S4
- old done-ticket tests asserting the old text -> S5 (amended in the test commit, D3)
- plugin cache without the exec bit on bin/wf -> hooks are unaffected (A3). Skills would fail loudly; ruled out because git and the plugin install keep the mode, and T122 S6 runs bin/wf directly
- `wf` not on PATH -> not relevant: callers use the plugin-root path (D1)
- ci.yml / pre-push -> out of scope (D2)

## Files
budget: 120
- skills/build/SKILL.md
- skills/ship/SKILL.md
- skills/roadmap/SKILL.md
- skills/audit/SKILL.md
- skills/ticket/SKILL.md
- skills/retro/SKILL.md
- skills/wrap/SKILL.md
- skills/autorun/SKILL.md
- skills/init-project/SKILL.md
- hooks/pre_tool.py
- hooks/session_start.py
- hooks/post_tool.py
- docs/architecture.md

## Reuse
- bin/wf:17 `verbs()` / `wf --help` listing -> the test validates skill verbs against `bin/wf --help` output, not a copied list
- features/test_T122_wf_cli.py:11-14 STEMS/VERBS derivation and `clean_env` -> test pattern
- hooks/pre_tool.py:246, hooks/session_start.py:22, hooks/post_tool.py:144 -> the three hook spawns to reroute (same `sys.executable` idiom)
- tools/audit.py:30-130 layer checks -> not used (they scan src imports, not prose)
- tests/test_hooks.py `run_hook` -> existing hook tests must still pass unchanged

## Dependencies
none

## Scenarios
Scenario: S1 No caller reaches a tool by its plugin tools/ path @E02-S1
  Given the repo's skills/**/*.md, agents/*.md, hooks/*.py, hooks/*.sh and hooks/hooks.json
  When the check scans them
  Then no file contains `CLAUDE_PLUGIN_ROOT}/tools`
  Fails if: any skill, agent or hook still contains `${CLAUDE_PLUGIN_ROOT}/tools` (on base: 20 lines in 9 skills)

Scenario: S2 Every skill tool call is a real wf verb, and none was lost
  Given each skill's tool calls on base (`tools/<stem>.py` names per SKILL.md)
  When the skills are read after the change
  Then each `${CLAUDE_PLUGIN_ROOT}/bin/wf <verb>` names a verb printed by `bin/wf --help`, in hyphenated form
  And each skill calls, through `bin/wf`, the same set of verbs (stems with `_` -> `-`) it called on base
  Fails if: a skill has no `bin/wf` calls, names an unknown or underscore verb (e.g. `render_status`), or drops a tool it called on base

Scenario: S3 Hooks spawn tools through bin/wf
  Given hooks/pre_tool.py (ledger), hooks/session_start.py (ghproject) and hooks/post_tool.py (gate)
  When their source is read
  Then each spawns its tool through the plugin's `bin/wf` with the verb, and no hook names a tools script by file (`"<stem>.py"` for any tools stem)
  And the existing hook test suite (tests/test_hooks.py, tests/test_runtime.py, tests/test_ledger.py) still passes
  Fails if: a hook still builds a path to `tools/<x>.py` or `with_name("<x>.py")` to run a tool

Scenario: S4 architecture.md states the bin/wf rule
  Given docs/architecture.md
  When it is read
  Then it contains no `CLAUDE_PLUGIN_ROOT}/tools`, and its skills/agents Layers line and its plugin-path invariant both name `${CLAUDE_PLUGIN_ROOT}/bin/wf`
  Fails if: the old `python3 ${CLAUDE_PLUGIN_ROOT}/tools/<x>.py` rule is still there

Scenario: S5 Done tickets' skill-text tests follow the new call form
  Given the amended features/test_T054_autorun.py, test_T066_audit_skill.py, test_T110_init_project_ci.py, test_T111_ci_protect.py (D3, A5)
  When the features suite runs
  Then they pass against skills that call `${CLAUDE_PLUGIN_ROOT}/bin/wf autorun|audit|ci-gen --vendor|ci-protect --apply`
  Fails if: the skills still use the `tools/<x>.py` path (the amended assertions fail on base)

## Base validation
TEST SHA: 4003ddb3a7427ff15521ec273c9cdd38e2e29e95
TESTS: features/test_T123_callers_use_wf.py features/test_T054_autorun.py features/test_T066_audit_skill.py features/test_T110_init_project_ci.py features/test_T111_ci_protect.py
RESULT S1: fail   (base; expected: any skill, agent or hook still contains ${CLAUDE_PLUGIN_ROOT}/tools)
RESULT S2: fail   (base; expected: a skill has no bin/wf calls; all 9 skills fail)
RESULT S3: fail   (base; expected: hooks still build tools/<x>.py or with_name("<x>.py") paths)
RESULT S4: fail   (base; expected: old python3 ${CLAUDE_PLUGIN_ROOT}/tools/<x>.py rule still in architecture.md)
RESULT S5: fail   (base; expected: amended T054/T066/T110/T111 assertions fail on the tools/<x>.py skill text)

TEST SHA: 1bebc29a9e51fdf91f1ccf877316ffa7383db508
TESTS: features/test_T029_roadmap_review.py features/test_T039_pull_before_read.py features/test_T066_audit_skill.py features/test_T104_trust_boundary_breaker_gate.py features/test_T109_ci_wait.py
RESULT S5: fail   (base; expected: T029, T039, T066:109, T104, T109 amended assertions fail on the old tools/<x>.py skill text)

## Build notes
Least sure about:
- hooks/session_start.py:23 bin/wf path now from __file__ (no longer wf.__file__); same root as other hooks.
- docs/architecture.md:26 invariant wording added to the plugin-path line.

## Verify 2026-12-13
GUARD: 0 fail, 0 warn
RESULT S1: pass
RESULT S2: pass
RESULT S3: pass
RESULT S4: pass
RESULT S5: pass
RUN test: pass
RUN lint: pass
RUN features: pass
SMOKE T123: not configured (exit 2)
CHECKS: none configured (sast/boundaries/dupes/mutate empty)
SECURITY: hooks spawn bin/wf with fixed list args, no shell; no issue.
NOTE: hooks/pre_tool.py deny message still says "tools/ledger.py" (prose only).

## Review
- hooks/post_tool.py:144 - done gate now runs through bin/wf; a broken launcher would make every `status: done` fail the gate (risk io)
- hooks/session_start.py:23 - ghproject pull path from `__file__` instead of `wf.__file__`; same clone root, builder least sure
- hooks/pre_tool.py:246 - ledger spawn via bin/wf; deny text still names "tools/ledger.py" (prose only, verifier NOTE)
- docs/architecture.md:26 - reworded plugin-path invariant (builder least sure); hooks may still import tools/wflib.py
- features/test_T029,T039,T066,T104,T109 - done-ticket tests amended under D3 beyond the four named; call text only, no assertion removed
- skills/*/SKILL.md - 20 calls rewritten; only S2's verb-set check reaches them, nothing runs them end to end
