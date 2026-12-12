# 0007 CI as the merge gate (Phase 1 of the 2026-12-12 audit plan)
status: accepted (user, 2026-12-12; D5 branch protection on main approved)

## Context
The 2026-12-12 external audit scored the plugin 73%. Its largest gap was that nothing outside the local
session enforces the checks: there is no `.github/workflows/`, and /ship merges with `gh pr merge` right after
`gh pr create`. Every check runs only inside a Claude session, so the evidence comes from the same session
that wrote the code. Projects made with /init-project have the same gap.

## Decision
D1 One source of truth: CI runs the harness `verbs` through `tools/run_verb.py` and nothing else.
`tools/ci_gen.py` renders `.github/workflows/ci.yml` from `.claude/verify-harness.yaml` (verbs, plus setup
steps detected from manifests). Hand-written CI steps would drift away from what the verifier checks.
D2 Drift is a failure: `ci_gen.py --check` exits 1 when `ci.yml` differs from what it would generate. The gate
runs it whenever `ci.yml` exists.
D3 This repo uses the generator for its own CI. It adds a `features` verb so the feature suite runs in CI.
D4 /ship waits for checks: `tools/ci_wait.py <pr>` polls `gh pr checks` and returns pass, fail or timeout.
/ship merges only on pass. On fail it shows the failing check names and run URL. On timeout it stops.
If the repo has a `ci.yml` but no checks are reported for the PR, that also counts as a failure. It does not
count as a pass.
D5 Server-side enforcement: branch protection on `main` requires the `ci` check, so a merge that skips
/ship is also refused. This is a GitHub settings change, so it needs the user's OK before it is applied.
D6 Third-party actions are pinned by commit SHA (checkout, setup-python, setup-uv, upload-artifact).
D7 Each run uploads `.claude/workflow-state/logs/` as an artifact, so every check's full log stays
available after the run.

## Tickets (build order)
| Id | Slug | Goal | Depends on |
| --- | --- | --- | --- |
| T108 | ci-gen-repo | `tools/ci_gen.py` renders ci.yml from harness verbs (+ `--check`); this repo's ci.yml generated and committed; `features` verb added | - |
| T109 | ship-waits-ci | `tools/ci_wait.py`; /ship step 7 merges only after checks pass; no-checks-with-ci.yml = fail | T108 |
| T110 | init-project-ci | /init-project writes ci.yml via ci_gen (stack setup detected from manifests); gate runs `ci_gen --check` when ci.yml exists | T108 |
| T111 | main-protection | `tools/ci_protect.py` applies/verifies "require `ci` check" on main via `gh api`; /init-project offers it; applied here only after the user approves | T109 |

## Exit criteria (Phase 1 is done when every line holds, with the evidence linked here)
E1 T108-T111 are `done` according to the gate. Their locked acceptance tests pass, the full unit and
feature suites pass, and lint is clean.
E2 Positive live proof: the PRs for T109-T111 each show a passing `ci` run (`gh pr checks` output saved).
E3 Negative live proof: on a throwaway PR whose test fails on purpose, CI fails, `ci_wait.py` exits non-zero,
/ship refuses to merge, and a direct `gh pr merge` is refused by branch protection. The PR is then closed and
its branch deleted.
E4 Drift proof: changing a harness verb without regenerating makes `ci_gen.py --check` and the gate fail.
Regenerating makes them pass. This is a feature test, so it runs in CI.
E5 Template proof: /init-project on a scratch Python repo and a scratch Node repo (scratchpad only, never
santa-tracker) generates a `ci.yml` that passes `--check` and has the right setup steps. The steps run
locally through run_verb and pass.

## Consequences
- Merges get slower by the length of a CI run (expected under 3 minutes here).
- /ship depends on GitHub Actions being available. An outage shows up as a timeout, and the user decides
what to do. /ship never merges without the checks.
- Phase 2 (security) plugs in as harness verbs, so CI picks it up with no CI-specific work.
  Its starting point is branch `wip/security-baseline`, which is unreviewed and must go through /ticket.
