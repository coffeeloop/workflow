---
id: T104
epic: E00
status: done
depends_on: []
ui: false
risk: [input]
---
## Goal
Decision 0006 D1/D2 enforced by code: `docs/architecture.md` states the trust boundary as an invariant, and a breaker
finding becomes a backlog row only when it names how a real input reaches it. `tools/backlog.py add` refuses a
`BREAK` line without `via <real caller | user command | builder | GitHub edit> <source>` (REASON, exit 1, no row);
the breaker writes that form and /build passes the whole BREAK line and records a refusal as `-> no backlog`.

## Out of scope
- Re-triaging existing backlog rows or reopening done tickets (0006 D3 already did the one pass).
- Checking that the named source exists (no tool can verify a caller claim; the named source makes it reviewable).
- Changing `--source` audit rows, non-BREAK findings (verifier notes, Review lines) or `review`/`merge`.
- ledger.py / gate.py BREAK counting (they read the ticket's `## Verify`, which keeps every BREAK line).

## Design input
DESIGN INPUT: D1 asked
- D1 What may follow `via` in a BREAK line?: Category + named source: one of the 4 categories (`real caller`, `user command`, `builder`, `GitHub edit`) followed by at least one word naming the concrete caller/command/file (e.g. `via real caller tools/ship.py:`); a bare category is refused (user 2026-12-06)

## Assumptions
- [x] A1 A finding is a BREAK when its text, after whitespace normalisation, starts with `BREAK ` (case-sensitive, the breaker's and ledger.py's form). Only those are gated; any other text is added as today (tests/test_backlog.py stays the regression check).
- [x] A2 Accepted: the line contains `via <category>` followed by whitespace and a source token that starts with neither whitespace nor `:`. Categories are exact and case-sensitive: `real caller`, `user command`, `builder`, `GitHub edit` (0006 D2 spelling). `via` may sit anywhere after `BREAK`, normally before the first `: ` (`BREAK <edge case> via <category> <source>: input -> expected vs actual`). A source containing `:` (`tools/ship.py:12`) is fine.
- [x] A3 Refused: no `via`; bare category (`via real caller:`, `via builder` at end); unknown category (`via hunch x`, `via github edit x` wrong case). Output is one stdout line `REASON BREAK without via <real caller|user command|builder|GitHub edit> <source>: no backlog row`, exit 1, docs/backlog.md byte-identical (or still absent).
- [x] A4 An accepted BREAK row keeps the full text including `BREAK ` and `via ...` as its goal, like existing rows (T103), so dedupe by text works unchanged.
- [x] A5 The gate applies to the ticket form `add <ticket> "<text>"` only; `add --source` (audit) rows are never BREAK findings and stay ungated.
- [x] A6 /build step 4 passes the whole BREAK line (`"<BREAK line>"`, not the text after `BREAK`) so the tool sees the prefix; on `REASON` it appends `<BREAK line> -> no backlog` under `## Verify` (already the documented path) and keeps "never filter or judge yourself": the tool filters.
- [x] A7 The breaker still returns findings with no real path, written without `via`, so they stay visible in `## Verify` at zero cost (0006 Consequences). Its return format names the `via <category> <source>` form and the four categories.
- [x] A8 The trust-boundary invariant is one bullet in `docs/architecture.md` `## Invariants` starting `Trust boundary:` and naming both sides from 0006 D1: trusted (args from our own skills/tools/hooks, pipeline-written files, Claude Code hook JSON; handle missing/empty, don't harden against crafted content) and untrusted (what the builder can touch around locked acceptance tests, ticket text edited on GitHub). Reasoning stays in the decision.

## Edge cases
- BREAK with no `via` -> S2
- bare category / unknown or wrong-case category -> S2
- source containing `:` (file:line) -> S2
- each of the 4 categories with a source -> S2
- non-BREAK text, `--source` rows, duplicate finding -> out of scope: unchanged, covered by tests/test_backlog.py and T066 tests
- no backlog table -> out of scope: existing REASON path (tests/test_backlog.py)
- `BREAK` not at the start (`note: BREAK ...`) -> not a BREAK per A1, added as today; the breaker always starts lines with it
- lowercase `break ...` -> not a BREAK per A1 (case-sensitive like ledger.py)

## Files
budget: 150
- tools/backlog.py
- agents/breaker.md
- skills/build/SKILL.md
- docs/architecture.md

## Reuse
- tools/backlog.py:41 `REASON` + exit 1 refusal path in `add`/`main` -> use (same style, no row written)
- tools/ledger.py:234 BREAK detection `\bBREAK\s+(?!none\b)\S` -> not reused (ledger is a separate tool; tools may not import each other); match the same case-sensitive prefix
- tools/wfcore/ticket.py:62 `sections()` -> not needed (architecture.md check is a test concern)
- none found for a BREAK validator or an Invariants reader (searched: BREAK, via, REASON, Invariants, architecture.md)

## Dependencies
none

## Scenarios
Scenario: S1 Trust boundary is an architecture invariant
  Given docs/architecture.md
  When its `## Invariants` section is read
  Then one bullet starts `Trust boundary:` and names as trusted: our own skills/tools/hooks arguments, files the pipeline writes, Claude Code hook JSON; and as untrusted: what the builder can touch around locked acceptance tests, and ticket text edited on GitHub
  Fails if: the Invariants section has no `Trust boundary:` bullet, or it omits either the trusted or the untrusted side

Scenario: S2 backlog.py add refuses a BREAK without a real input path
  Given a repo with a backlog table and a ticket T009
  When `backlog.py add <ticket> "<line>"` runs with each of: `BREAK empty id: '' -> refused vs accepted` (no via), `BREAK empty id via real caller: '' -> x vs y` (bare category), `BREAK empty id via builder` (bare, end of line), `BREAK empty id via hunch tools/x.py: a -> b vs c` (unknown category), `BREAK empty id via github edit ticket body: a -> b vs c` (wrong case)
  Then each prints one `REASON` line mentioning `via`, exits 1, and docs/backlog.md is byte-identical
  And `backlog.py add` with one line per category, `BREAK c<n> via real caller tools/ship.py:12: a -> b vs c`, `... via user command /ticket T1x: ...`, `... via builder test file path: ...`, `... via GitHub edit ticket body: ...`, each prints `BACKLOG T<nnn>: <full line>`, exits 0 and adds one row whose goal holds the full line, `via` part included
  And `backlog.py add <ticket> "plain finding text"` still adds a row (exit 0)
  Fails if: any refused BREAK line adds a row, exits 0, or changes docs/backlog.md; or a valid via line is refused or loses its via text

Scenario: S3 breaker returns the via form
  Given agents/breaker.md
  When its return-line instruction is read
  Then it gives the BREAK format with `via <real caller | user command | builder | GitHub edit> <source>` naming all four categories, and says a finding with no real input path is returned without `via` (it stays in Verify, no backlog row)
  Fails if: the breaker's return format lacks `via` or any of the four categories

Scenario: S4 /build passes the whole BREAK line and records refusals
  Given skills/build/SKILL.md
  When step 4 (Break) is read
  Then it runs `backlog.py add <ticket path> "<BREAK line>"` with the whole line, and on a `REASON` appends the BREAK line with `-> no backlog` under the latest `## Verify`
  Fails if: step 4 passes `<BREAK text>` (or anything but the whole BREAK line) to backlog.py, or drops the `-> no backlog` record for a refusal

## Base validation
TEST SHA: b01d844e7f6e86284c9c15e772ac6cb8aec0d535
TESTS: features/test_T104_trust_boundary_breaker_gate.py
RESULT S1: fail   (base; expected: no Trust boundary: bullet in Invariants)
RESULT S2: fail   (base; expected: refused BREAK lines add a row and exit 0)
RESULT S3: fail   (base; expected: breaker return format lacks via)
RESULT S4: fail   (base; expected: step 4 passes <BREAK text>)

TEST SHA: 0981e86d206c603fffef351fcebb30e21e1b26ae
TESTS: features/test_T104_trust_boundary_breaker_gate.py
RESULT S1: fail   (base b31c37e; expected: no Trust boundary: bullet in Invariants)
RESULT S2: fail   (base b31c37e; expected: refused BREAK lines add a row and exit 0)
RESULT S3: fail   (base b31c37e; expected: breaker return format lacks via)
RESULT S4: fail   (base b31c37e; expected: step 4 passes <BREAK text>)

## Build notes
Least sure about:
- tools/backlog.py:~140 gate sits in main (ticket form only), before add(); a missing backlog table with a bad BREAK reports the via REASON first.

## Verify 2026-12-06
RESULT S1: pass
RESULT S2: pass
RESULT S3: pass
RESULT S4: pass
GUARD: 0 fail, 0 warn
CHANGED: agents/breaker.md skills/build/SKILL.md tools/backlog.py
RUN test: pass
RUN lint: fail
ERROR features/test_T104_trust_boundary_breaker_gate.py:17:66 FURB167 Use of regular expression alias `re.S` (and :73 `re.M`); log .claude/workflow-state/logs/T104-lint.log
Also: features/ unittest 242 tests OK. Lint is clean on tools/. The failure is only in the locked acceptance test file, so the builder can't fix it. It needs /ticket.
SMOKE T104: not configured
checks: sast/boundaries/dupes/mutate empty, skipped
Security (risk: input): no concrete issue. backlog.py:~152 VIA regex runs on whitespace-normalised text with bounded patterns, no injection or ReDoS path.

[CLARIFICATION RESOLVED 2026-12-06, user approved via /ticket T104] The locked acceptance test fails lint (`uvx ruff check .`: FURB167 at features/test_T104_trust_boundary_breaker_gate.py:17, `re.S | re.M`). The fix is a lint-only revision to `re.DOTALL | re.MULTILINE`, with the same behaviour and a new TEST SHA pair. The lock hook restores the file once the ticket is past ready. Approve the revision via /ticket T104?

## Verify 2026-12-06
RESULT S1: pass
RESULT S2: pass
RESULT S3: pass
RESULT S4: pass
WARN .claude/github-project.json: not in ## Files
GUARD: 0 fail, 1 warn
RUN test: pass
RUN lint: pass
features: python3 -m unittest discover -s features -p "test_*.py": 242 tests OK
SMOKE: not configured (add `smoke:` to .claude/verify-harness.yaml)
checks.*: all empty, skipped
security (risk: input): tools/backlog.py regex gate reviewed; no concrete issue (compiled regex, no shell/path use of text).
BREAK placeholder source: `BREAK x via builder -> y` and `BREAK x via real caller - : a` -> expected refused (a source must name a concrete caller/command/file per D1) vs actual accepted (VIA regex only needs a non-space, non-colon char) -> T105
BREAK via in the expected/actual half: `BREAK x: input via builder foo vs y` -> accepted by design per A2; borderline -> T106
HELD 10

## Review
- tools/backlog.py:31 - VIA source check is one non-space, non-colon char; quoted examples inside a finding (`via builder -> y`) satisfy it, which is how this ticket's own two BREAKs got rows (T105, T106).
- tools/backlog.py:153 - gate lives in main(), ticket form only; `--source` rows bypass it by design (A5), and a bad BREAK with no backlog table reports the via REASON first.
- skills/build/SKILL.md:17 - installed plugin 0.10.44 still passes `<BREAK text>` until /ship bumps the version; this run filed its breaks with the repo's tools/backlog.py.
- docs/architecture.md:27 - new Trust boundary invariant is re-injected after compaction; wording sets what /ticket hardens from now on.
