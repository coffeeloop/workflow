---
id: T086
epic: E00
status: done
depends_on: []
ui: false
risk: []
---
## Goal
tools/wflib.py (563 lines, top audit hotspot) is split by responsibility into a stdlib-only package `tools/wfcore/`,
so later tickets (T072/T073 on design_input_problem) edit a small module. Every importer keeps working unchanged:
`import wflib as wf` and by-path loads of tools/wflib.py see the same names.

## Out of scope
- Changing any behavior, signature or regex of a moved name (pure move; bug fixes stay in their own rows, e.g. T072/T073/T103).
- Changing importers (hooks/, tools/*.py, tests/, features/): they keep `import wflib`.
- Splitting other large files or long functions the audit flags elsewhere.

## Design input
DESIGN INPUT: D1 asked
- D1 Split shape for tools/wflib.py: package + re-export; no importer changes, layer rule keeps importers pointed at the wflib entry point (user 2026-12-05)

## Assumptions
- [x] A1 The re-export entry point stays the file tools/wflib.py (not tools/wflib/__init__.py): locked acceptance tests features/test_T032 and features/test_T071 load `REPO/tools/wflib.py` by path with spec_from_file_location, and a `wflib/` dir would shadow the file for `import wflib`. The parts go in sibling package `tools/wfcore/`. This is D1's shape with the facade at the old path.
- [x] A2 tools/wflib.py is only a facade: it makes `tools/` importable (sys.path insert of its own dir, the existing pattern in tools/*.py) and re-exports by explicit `from wfcore.<mod> import ...` lists, so a by-path load with nothing on sys.path still works.
- [x] A3 Only public names (no leading underscore) are re-exported. Underscore helpers (`_scalar`, `_closes`, `_strip_comment`, `_split_paths`) are used by no importer outside wflib (grep of hooks/ tools/ tests/ features/).
- [x] A4 Grouping (module names avoid stems of tools/*.py, because audit.py's layer check matches import words against file stems, e.g. `backlog` would hit tools/backlog.py):
  - `wfcore/ticket.py`: STATUSES, LOCKED, FM, SC, RES, TESTS, TEST_SHA, DRY_RUN, BLOCKED, MARKERS, read, FENCE, heading_mask, fence_scan, sections, design_input_problem, dry_run, base_not_failing, tickets, parse, test_paths, test_sha, test_baselines, locked_tests, is_under
  - `wfcore/edit.py` (ticket mutation): set_field, VERIFY_HEAD, rotate_verify, append_section
  - `wfcore/yamlish.py`: parse_yaml and its helpers, harness, console_allow
  - `wfcore/gitio.py`: git_out, missing_at_sha
  - `wfcore/hookio.py` (event logging, hook I/O): state_dir, actor, session_ticket, remember_ticket, log_event, load_json, hook_input, project_root, rel_to, emit, pre_decision, notify, today
  - `wfcore/runs.py`: ERROR_LINE, error_lines, logs_dir, write_run, e2e_problems, port_busy, busy_ports
  - `wfcore/tables.py`: CELL_SPLIT, table, FROM, findings
  The builder may move a name to another module when a dependency cycle demands it; S1 pins only the six anchors.
- [x] A5 Submodules import each other with absolute `from wfcore.x import ...` (tools/ is on sys.path via the facade or the caller) and never import `wflib` (no cycle back through the facade).
- [x] A6 docs/architecture.md: Layers prose and the ```layers block gain `tools/wflib.py -> tools/wfcore/*.py` and `tools/wfcore/*.py -> tools/wfcore/*.py`, listed before `tools/*.py` (audit uses the first fnmatch rule and `*` matches `/`); hooks and tools/*.py keep `-> tools/wflib.py`. README.md:695 row updated.
- [x] A7 Thresholds come from tools/audit.py (MAX_FILE 400, MAX_FUNC 60); no new numbers.
- [x] A8 Budget is diff lines (adds + deletes) in non-test files; a pure move of ~560 lines costs ~1150, so budget 1300.

## Edge cases
- by-path load of tools/wflib.py with tools/ not on sys.path (T032/T071) -> S1
- a name lost in the move, or re-exported as a copy instead of the moved object -> S1
- circular import between submodules or back through wflib -> S1 (both loads must succeed) and S3
- submodule importing a CLI tool or third-party package -> S3
- module stem colliding with a tools/*.py stem in audit's layer check -> S3 (audit layer findings)
- new module still over the size limit -> S2
- empty/malformed input to moved functions -> out of scope: behavior unchanged, covered by the existing 227 tests
- plugin cache copy missing the package -> out of scope: the marketplace install copies the whole repo tree

## Files
budget: 1300
- tools/wflib.py
- tools/wfcore/__init__.py
- tools/wfcore/ticket.py
- tools/wfcore/edit.py
- tools/wfcore/yamlish.py
- tools/wfcore/gitio.py
- tools/wfcore/hookio.py
- tools/wfcore/runs.py
- tools/wfcore/tables.py
- docs/architecture.md
- README.md

## Reuse
- tools/wflib.py: every function is moved, not rewritten.
- tools/audit.py:24 MAX_FILE/MAX_FUNC and :86 layer_rules/:102 layer_findings -> S2/S3 measure with the audit itself.
- tools/*.py `sys.path.insert(0, str(Path(__file__).resolve().parent))` pattern -> facade uses it.

## Dependencies
none

## Scenarios
Scenario: S1 every wflib name comes from a wfcore module, through both import routes
  Given the list of public module-level names defined in tools/wflib.py at base (functions, regexes, constants)
  When wflib is loaded by `import wflib` with tools/ on sys.path, and separately by spec_from_file_location on tools/wflib.py in a fresh interpreter with tools/ not on sys.path
  Then each load succeeds, each base name is present, and each is the very same object as an attribute of some `wfcore.<mod>` module; and `parse`, `set_field`, `parse_yaml`, `git_out`, `log_event`, `table` live in six different wfcore modules
  Fails if: tools/wfcore is missing, a base name is missing or defined in wflib.py itself, a by-path load raises ImportError, or the six anchors share a module

Scenario: S2 no file of the split is over the audit's size limits
  Given a temp copy of the repo's tools/, hooks/ and docs/architecture.md
  When `python3 tools/audit.py <tmp>` runs
  Then it prints no `FINDING file-size` and no `FINDING function-size` line for tools/wflib.py or any tools/wfcore/*.py file
  Fails if: tools/wflib.py (563 lines on base) or any wfcore module is reported over 400 lines, or any of their functions over 60

Scenario: S3 wfcore depends only on the stdlib and itself, and the layer rules say so
  Given every tools/wfcore/*.py file and docs/architecture.md
  When their imports are parsed and `python3 tools/audit.py` runs on a temp copy
  Then each wfcore import is a stdlib module (sys.stdlib_module_names) or `wfcore`/`wfcore.<x>`, none imports `wflib` or a tools/*.py tool; the ```layers block has a `tools/wfcore/*.py` rule; audit prints no `FINDING layer` line for tools/wflib.py or tools/wfcore/*
  Fails if: tools/wfcore has no modules, a wfcore module imports wflib, a CLI tool or a non-stdlib package, the layers block lacks a wfcore rule, or audit reports a layer finding for the split files

## Base validation
TEST SHA: 5bd38d4
TESTS: features/test_T086_split_wflib.py
RESULT S1: fail   (base; expected: tools/wfcore is missing)
RESULT S2: fail   (base; expected: tools/wflib.py 563 lines over 400; test asserts wfcore modules exist first)
RESULT S3: fail   (base; expected: tools/wfcore has no modules)

## Build notes
Least sure about:
- tools/wflib.py:1 facade import block (ruff reformatted the multi-name imports); a name missed here would break importers silently.
- tools/wfcore/ticket.py:1 imports yamlish for `_strip_comment`/`harness` (private helper crosses modules by design).

## Verify 2026-12-05
RESULT S1: pass
RESULT S2: pass
RESULT S3: pass
GUARD: 0 fail, 0 warn
RUN test: pass (tests/, 72 tests); features/ 230 tests OK; ruff check features/ tools/ hooks/ tests/: All checks passed
SMOKE: not configured (exit 2)
Checks (sast/boundaries/dupes/mutate): all empty, skipped. Security: risk empty, skipped.

## Review
- tools/wflib.py:9 - facade inserts tools/ into sys.path on every load; by-path loads (T032/T071) rely on it, check no importer depends on path order
- tools/wfcore/ticket.py:5 - imports private `_strip_comment` across modules (read() frontmatter comments); a rename in yamlish breaks ticket parsing
- docs/architecture.md:14 - layers block gains wflib -> wfcore and wfcore -> wfcore rules ahead of `tools/*.py` (first fnmatch match wins in audit)
- tools/wfcore/hookio.py:1 - largest behavior surface for hooks (log_event, session_ticket, emit); pure move, covered by existing hook tests only
