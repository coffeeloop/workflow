# 0001 Convergent review, growth caps, post-hoc test lock
Date: 2026-12-03. Status: accepted (user, architecture session). Input to /roadmap. No UI (`mockup: none`).

## Why
Goal of the plugin: a factory that keeps Claude on track (design -> roadmap -> ticket -> build -> verify -> break -> ship),
rules enforced by code not prompt text, files kept lean, user watches the board instead of babysitting. Later adapted to
a work team (PM + devs, Jira/GitLab).

Observed: rework, not code volume. T002's code diff is ~100 lines; its ticket log is 345 lines over 8 verify rounds.
T001: +942 lines vs a 400 budget, 3 breaker rounds. Both tickets build parsers of untrusted text (shell commands,
agent replies).

Root cause: review has no stopping rule.
1. The breaker's brief is open-ended ("find inputs where the change is wrong"); every `BREAK` blocks, is never
   validated, and is never compared with main. T002 round 6 blocked on glob/brace/case gaps that main has too.
2. Tickets promise open sets ("deny any write to a locked test"); `## Out of scope` grows reactively each round.
3. Each fix adds parser surface, which gives the breaker new bypasses. Predicting writes from shell text can't be done
   completely; guard_diff already backstops every such write at verify.
4. Self-hosting friction: the installed plugin enforces on the repo that's changing it (STATUS gotchas).

Separately, nothing limits accumulation: every new hook check, agent or skill stays forever, and ticket files are
append-only logs every agent re-reads.

## Decisions
- D1 Review converges. A ticket fails review only on (a) a failing ticket scenario or (b) a regression: behavior that
  passes on main and fails on the branch. The tool decides (b) from evidence the breaker supplies (each failing probe
  also run against main), not the orchestrator by hand. Every other finding (breaker or reviewer, any priority)
  becomes a backlog row quoted verbatim with `(from T<id>)`, and the ticket ships.
- D2 Test lock is checked after the fact, not predicted. After each tool call a hook compares locked tests with their
  committed baseline and restores + reports any change. Remove the Bash command-text parsing from hooks/pre_tool.py
  (the "one out" for this work). Non-Bash write tools may still be denied up front (cheap, exact).
- D3 Deferred (user, 2026-12-03). Size caps dropped: individual size isn't the concern. The concern is the number of
  things (hooks, checks, agents, skills) accumulating. Solve later; not in this roadmap.
- D4 Evidence-based pruning. /retro flags controls that never fired across N tickets as removal candidates. Flag
  only; the user decides. (Only 1 ticket of data today, so nothing qualifies yet.)
- D5 Ticket stays the handoff, not the log. Only the latest `## Verify` lives in the ticket; earlier rounds move to a
  per-ticket log file outside the agents' reading path. Budget counting excludes docs/ churn.

## T002 disposition
Keep its guard_diff half (per-file TEST SHA baselines: A1-A4, A8, S1-S3); it works. Drop the shell-parser half
(A5-A7, S4-S8 Bash cases); D2 replaces it. /roadmap and /ticket decide whether that's a T002 revision or a new ticket.

## Non-goals / anti-goals
- Not a sandbox against a malicious builder. Threat model: a sloppy builder; guard_diff at verify is the guarantee.
- Not more prompt text. Each decision lands as a tool/hook check or a removal.
- Failure even if it works: the plugin's own code or per-session text grows release over release.

## Suggested order (for /roadmap to confirm)
1. D1 review convergence (unblocks every later ticket).
2. D2 post-hoc lock + T002 guard_diff half; removes the Bash parser.
3. D5 ticket log split.
4. D4 retro pruning flag.

## Left to the builder / /ticket
How the breaker reports main-vs-branch evidence, restore mechanics
(git show <sha>:path), log file location.
