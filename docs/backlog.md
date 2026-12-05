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
| T006 | retro-prune-flag | /retro flags controls that never fired across N tickets as removal candidates; flag only (D4) | - | - | 150 | tools, skills | ticketed |
| T008 | break-apostrophe-in-value | BREAK apostrophe in value: `a: it's # c` keeps the comment (lone ' opens a quote in _strip_comment); set_field then drops the comment on rewrite (from T007) | - | - | - | - | planned |
| T009 | break-unbalanced-quote-with | BREAK unbalanced quote with list: `a: [don't] # c` keeps the comment inside the list item (same cause) (from T007) | - | - | - | - | planned |
| T010 | wf-res-lacks-re | wf.RES lacks re.MULTILINE: gate.py findall sees only a RESULT line at the very start of ## Verify, so a section starting with GUARD fails and later RESULT lines are never checked (found shipping T007) (from T007) | - | - | - | - | done |
| T011 | break-symlink-escape-locked | BREAK symlink escape: locked features/test_x.py replaced by a symlink to a file outside the repo -> lock_restore's dest.write_bytes follows the symlink and overwrites the outside file with the baseline; unlink dest first when is_symlink() (hooks/post_tool.py) (from T004) | - | - | - | - | planned |
| T012 | break-path-with-spaces | BREAK path with spaces in TESTS: `TESTS: features/te st.py` is never locked because wflib._split_paths splits on whitespace; edits are neither restored nor blocked (predates T004) (from T004) | - | - | - | - | planned |
| T013 | break-fenced-heading-a | BREAK fenced heading: a `## Verify` line inside a ``` fence (after two real Verify rounds) is parsed as a heading; rotate_verify cuts the fence in half, the ticket keeps an unclosed fence and the log gets the rest (tools/wflib.py rotate_verify, no fence tracking) (from T005) | - | - | - | - | planned |
