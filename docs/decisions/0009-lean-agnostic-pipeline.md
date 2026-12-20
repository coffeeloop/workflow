# 0009 Lean, model- and harness-agnostic pipeline
status: accepted (user, 2026-12-20)

## Context
RETRO.md after 64 tickets: the deep-tier ticket session is 52% of spend because it also orchestrates build, wrap and
ship; pricing all workflow tokens at Opus would cost only ~7% more, so cheap models are not where the savings are.
Every ticket pays a fixed pipeline cost, even 15-line ones. Breaker rows flow straight into the backlog (199 findings,
24 fixed). Nobody reviews whole-system design: duplicate blocks rose 132 -> 170, test:src is 1.98, and every ticket but
one overran its line budget. Prompts and config name Claude models, so handing the workflow to OpenCode or Codex with
another vendor's models means rewriting them.

## Decision
D1 Tiers, not models. Prompts name `deep | standard | fast`; `.workflow/models.yaml` maps tier -> model per host.
D2 Scripts for deterministic steps: `wf check` replaces the verifier agent; wrap, ship, status and orchestration are scripts.
D3 The interactive session ends at `ready` and starts `wf run` in the background. Supersedes 0008 D3's "/build calls
   `wf run`" in that no model orchestrates on any host.
D4 Lanes S / M / L by size, risk and how clear the spec is. Lane L spikes before tests are locked.
D5 A fresh deep-tier agent reviews the diff for design (reuse, DRY, layers) and is the only path from findings to the
   backlog, at most 2 rows per ticket. Breaker runs only on `risk:` or lane L. Supersedes 0002 V2 and 0006 D2.
D6 Builder context pack, shared test fixtures, and a ratchet on new duplication; budget counts source lines only.
   A deep-tier sweep per epic proposes at most 3 refactor rows.
D7 `wf run` records usage per step on every host; /retro reads that.
D8 The old roadmap's planned rows are dropped or folded into the new epics; nothing is renumbered.

## Kept
0002 locked tests and the 3-round cap; 0005 design input to the user; 0007/0008 D1 enforcement in git and CI;
0008 D2 one `wf` entry point; 0008 D4 prompts written once, adapters generated.

## Exit criteria
E1 `grep -riE 'opus|sonnet|haiku|gpt-|gemini'` over prompts/ finds nothing; models appear only in models.yaml.
E2 In a scratch repo, the same ready ticket merges through `wf run` on Claude Code, Codex and OpenCode, each with its
   own tier mapping, and each run's usage appears in /retro.
E3 No model process runs during check, wrap or ship (ledger shows none for those steps).
E4 Duplicate blocks in this repo are below 132 and the ratchet holds them there.
