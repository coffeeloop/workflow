# Backlog
Written by /roadmap, updated by /ticket. One row per ticket, in build order.
Design: docs/design.md

| Id | Slug | Goal (one line) | Epic | Depends on | Est. lines | Layers | Status |
| --- | --- | --- | --- | --- | --- | --- | --- |
| T001 | code-quality-reviewer | Code-quality reviewer + review fan-out | - | - | 400 | skills, agents, tools | done |
| T003 | review-converges | Review fails only on a failing scenario or a regression vs main, decided by a tool from breaker main-vs-branch evidence; every other finding becomes a backlog row (D1) | - | - | 250 | agents, skills, tools | planned |
| T002 | test-lock-precision | Narrowed: guard_diff checks each acceptance test against its own TEST SHA (S1-S3); Bash-parser half moves to T004 and its pre_tool.py changes are reverted | - | - | 150 | tools | ticketed |
| T004 | post-hoc-test-lock | After each tool call a hook compares locked tests with their baselines and restores + reports changes; Read and Bash are no longer blocked by command text; Bash parser removed from pre_tool.py (D2) | - | T002 | 200 | hooks, tools | planned |
| T005 | ticket-log-split | Ticket keeps only its latest ## Verify; earlier rounds go to a per-ticket log; budget excludes docs/ churn (D5) | - | T003 | 200 | skills, tools | planned |
| T006 | retro-prune-flag | /retro flags controls that never fired across N tickets as removal candidates; flag only (D4) | - | - | 150 | tools, skills | planned |
| T007 | frontmatter-comments | wflib.read() strips inline `# comment` from frontmatter values; templates/docs/design.md ships `status: draft     # ...`, so the design gate never sees `approved` (found in /roadmap 2026-12-04) | - | - | 30 | tools | planned |
