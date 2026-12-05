# Backlog
Written by /roadmap, updated by /ticket. One row per ticket, in build order.
Design: docs/design.md

| Id | Slug | Goal (one line) | Epic | Depends on | Est. lines | Layers | Status |
| --- | --- | --- | --- | --- | --- | --- | --- |
| T001 | code-quality-reviewer | Code-quality reviewer + review fan-out | - | - | 400 | skills, agents, tools | done |
| T003 | review-converges | Dropped: superseded by decision 0002 (single verify gate, breaker advisory); done in the 0002 reset | - | - | 250 | agents, skills, tools | dropped |
| T007 | frontmatter-comments | wflib.read() strips inline `# comment` from frontmatter values; templates/docs/design.md ships `status: draft     # ...`, so the design gate never sees `approved` (found in /roadmap 2026-12-04) | - | - | 30 | tools | done |
| T002 | test-lock-precision | Narrowed: guard_diff checks each acceptance test against its own TEST SHA (S1-S3); Bash-parser half (A5-A7) obsolete per 0002, drop on /ticket revision; salvage guard_diff work from its branch | - | - | 150 | tools | done |
| T004 | post-hoc-test-lock | After each tool call a hook compares locked tests with their baselines and restores + reports changes (D2); Bash parser already removed in 0.10.1 | - | T002 | 200 | hooks, tools | done |
| T005 | ticket-log-split | Ticket keeps only its latest ## Verify; earlier rounds go to a per-ticket log; budget excludes docs/ churn (D5) | - | - | 200 | skills, tools | done |
| T006 | retro-prune-flag | /retro flags controls that never fired across N tickets as removal candidates; flag only (D4) | - | - | 150 | tools, skills | done |
| T008 | break-apostrophe-in-value | BREAK apostrophe in value: `a: it's # c` keeps the comment (lone ' opens a quote in _strip_comment); set_field then drops the comment on rewrite (from T007) | - | - | - | - | done |
| T009 | break-unbalanced-quote-with | BREAK unbalanced quote with list: `a: [don't] # c` keeps the comment inside the list item (same cause) (from T007); merged into T008 | - | - | - | - | dropped |
| T010 | wf-res-lacks-re | wf.RES lacks re.MULTILINE: gate.py findall sees only a RESULT line at the very start of ## Verify, so a section starting with GUARD fails and later RESULT lines are never checked (found shipping T007) (from T007) | - | - | - | - | done |
| T011 | break-symlink-escape-locked | BREAK symlink escape: locked features/test_x.py replaced by a symlink to a file outside the repo -> lock_restore's dest.write_bytes follows the symlink and overwrites the outside file with the baseline; unlink dest first when is_symlink() (hooks/post_tool.py) (from T004) | - | - | - | - | done |
| T012 | break-path-with-spaces | BREAK path with spaces in TESTS: `TESTS: features/te st.py` is never locked because wflib._split_paths splits on whitespace; edits are neither restored nor blocked (predates T004) (from T004) | - | - | - | - | done |
| T013 | break-fenced-heading-a | BREAK fenced heading: a `## Verify` line inside a ``` fence (after two real Verify rounds) is parsed as a heading; rotate_verify cuts the fence in half, the ticket keeps an unclosed fence and the log gets the rest (tools/wflib.py rotate_verify, no fence tracking) (from T005) | - | - | - | - | ticketed |
| T014 | break-window-0-window | BREAK --window 0: `--window 0` -> error or ignored vs actual: exit 0, `done[-0:]` selects ALL done tickets, header "Last 0 tickets", lines "0 fires in the last 0 tickets" (from T006) | - | - | - | - | planned |
| T015 | break-window-2-window | BREAK --window -2: `--window -2` -> rejected vs actual: exit 0, nonsense window (done[-(-2):] slices from index 2), no validation (from T006) | - | - | - | - | planned |
| T016 | break-window-abc-window | BREAK --window abc: `--window abc` -> clean error vs actual: ValueError traceback at ledger.py main() int() (from T006) | - | - | - | - | planned |
| T017 | break-window-no-value | BREAK --window (no value): `ledger.py <root> --window` -> clean error vs actual: IndexError traceback (from T006) | - | - | - | - | planned |
| T018 | break-window-3-window | BREAK --window=3: `--window=3` -> override (A4) vs actual: exit 0, silently ignored, default 5 used (no "Last 3" column) (from T006) | - | - | - | - | planned |
| T019 | ledger-py-instant-raises | ledger.py instant() raises ValueError on a malformed event ts ("garbage"), crashing the whole /retro report; T006 edge cases say such an event should count all-time only (from T006) | - | - | - | - | planned |
| T020 | guard-diff-budget-counts | guard_diff budget counts features/test_*.py acceptance tests as non-test lines (T006: 209 counted vs 65 real code lines) (from T006) | - | - | - | - | planned |
| T021 | break-unterminated-token-start | BREAK unterminated token-start quote whose comment has a same-type quote (A2): `'abc # it's` -> expected `'abc` vs actual `'abc # it's` (later quote in the comment counts as closer; tools/wflib.py:306 `ch in line[i+1:]` scans the comment too) (from T008) (from T008) | - | - | - | - | planned |
| T022 | break-hardlink-at-test | BREAK hardlink at test path: features/test_x.py hard-linked to a file outside the repo -> outside file untouched vs actual: dest.write_bytes truncates the shared inode and overwrites the outside file with the baseline (hooks/post_tool.py ~L74; unlink dest whenever it exists, then write) (from T011) | - | - | - | - | done |
| T023 | break-in-repo-symlinked | BREAK in-repo symlinked parent: features/ replaced by a symlink to src/ -> restore should not write into a non-test location vs actual: passes the outside-repo check and overwrites src/test_x.py through the link (from T011) | - | - | - | - | planned |
| T024 | not-run-match-too | NOT RUN match too loose: hooks/post_tool.py treats `NOT RUN` anywhere in ## Base validation (e.g. inside a RESULT note) as a dry run, skipping the TESTS existence check, the TEST SHA/TESTS checks and the lock itself; match only the `BASE <sha>: NOT RUN` line (from T012) | - | - | - | - | planned |
