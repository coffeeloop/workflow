---
status: approved
mockup: none
---
# Design
Rewritten by /roadmap on 2026-12-20 for decision 0009 (lean, model- and harness-agnostic pipeline). Earlier design
(0001, 0002, 0008) is history in `docs/decisions/`; what still holds is restated here.

## Users and needs
- Solo developer (the author): hands a ticket to any agent harness (Claude Code, Codex, OpenCode) on any vendor's
  models and gets a merged, verified change, at the lowest spend that keeps the quality of one strong model working alone.
- The agents: a role prompt that names a capability tier, never a model; a short ticket; inputs as paths and result lines.

## Screens
None. No UI; nothing for `ui: true` tickets to match.

## Flows
- Interactive (any harness): design -> roadmap -> ticket, on the deep tier, with the user. The session ends when the
  ticket is `ready` and hands off to `wf run T<nnn>` in the background; the user can start the next ticket at once.
- Lane S (<=50 source lines, no `risk:`, no UI): one standard-tier agent writes test + code -> `wf check` -> `wf ship`.
- Lane M (default): standard-tier tests (locked) -> standard-tier build -> `wf check` -> deep-tier diff review -> `wf ship`.
  Fix rounds resume the same builder with the failure lines; max 3 rounds, then stop for the user.
- Lane L (exploratory): deep-tier spike on a throwaway branch -> findings into the ticket -> branch deleted -> lane M.
- Check: `wf check` is a script, no model: test lock, every harness check verb (in parallel), smoke, gate, duplicate and
  function-size ratchet on changed lines. A model reads the diff for security only on `risk:` tickets.
- Review: a fresh deep-tier agent reads only the ticket and the diff (plus breaker output when the breaker ran) and returns
  approve | rework <file:line why> . It is the only path from findings to the backlog, at most 2 rows per ticket.
- Breaker: standard tier, only on `risk:` or lane L tickets; advisory input to review.
- Sweep: at each epic end (or every 8 done tickets) a deep-tier pass over `wf audit` proposes at most 3 refactor rows.
- Wrap and ship: scripts. Resume note rendered from ticket and backlog state; board/issue sync once, at ship.
- Hosts: a host is one adapter file behind one contract (run a role prompt headless on a tier, in a directory, with a
  timeout; return result lines and a usage record) plus generated instruction files. Enforcement stays in git and CI
  (pre-push + `ci` check + branch protection); host hooks are a fast path only.

## Decisions
- 0009 D1 Prompts name a tier (deep | standard | fast); `.workflow/models.yaml` maps tier -> model per host. Beat:
  model names in prompts (vendor lock-in, edits on every model release).
- 0009 D2 Deterministic steps are scripts (check, wrap, ship, status, orchestration). Beat: a model running commands.
- 0009 D3 Interactive session ends at `ready`; `wf run` orchestrates. Beat: the deep-tier session orchestrating build
  (52% of spend in RETRO.md was the ticket step).
- 0009 D4 Lanes by size and risk. Beat: one fixed pipeline per ticket (fixed cost of $1.30+ even for a 15-line change).
- 0009 D5 Deep-tier diff review owns design quality and gates findings into the backlog. Beat: breaker rows straight
  into the backlog (199 findings, 24 fixed) and no reviewer of whole-system design.
- 0009 D6 Builder gets a context pack (neighbors, call sites, helpers, fixtures); tests use shared fixtures; a ratchet
  refuses new duplication. Beat: builder reading only `## Files` (duplicates 132 -> 170).
- 0009 D7 Usage is recorded by `wf run` per step, on every host. Beat: ledger.py reading Claude session files.
- Kept: locked acceptance tests (D2 of 0002), enforcement in git/CI (0008 D1), one `wf` entry point (0008 D2), prompts
  written once with generated adapters (0008 D4), design input always goes to the user (0005), threat model is a sloppy
  builder, not a malicious one.

## Out of scope
- Mid-request model failover between vendors (opencode/PORTING.md lists the open problems); a run stops at a step
  boundary instead.
- Sandboxing against a deliberately adversarial builder.
- Cursor and Gemini adapters (any host fits the contract later; not planned now).
- An A/B benchmark against a single strong model (after this roadmap ships).
