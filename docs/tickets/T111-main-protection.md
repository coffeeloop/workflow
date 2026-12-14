---
id: T111
epic: E01
status: done
depends_on: [T109]
ui: false
risk: [io]
---
## Goal
`tools/ci_protect.py` checks whether `main` requires the `ci` check and, with `--apply`, turns that on via `gh api`.
That way a merge that skips /ship is refused server-side (decision 0007 D5). /init-project offers to run it. It is applied
live to this repo once the user has made the repo public (D1).

## Out of scope
- Making the repo public. That is the user's action (D1); the live apply and the 0007 E3 proof are recorded under Build notes.
- Rulesets (classic branch protection only), protecting branches other than the one `--branch` names.
- /ship handling "branch out of date" (not needed: not strict, D3).
- Removing or loosening protection.

## Design input
DESIGN INPUT: D1, D2, D3, D4 asked
- D1 This repo is private on a free plan and GitHub refuses branch protection (HTTP 403, "Upgrade to GitHub Pro or make this repository public"). How to handle it: the user makes coffeeloop/workflow public, then protection is applied live here (user 2026-12-13)
- D2 Include administrators (enforce_admins): yes, nobody can merge without a passing `ci`, the admin included (user 2026-12-13)
- D3 Require the branch to be up to date before merge (strict): no, `ci` passing on the PR head is enough (user 2026-12-13)
- D4 Main already has protection: keep every existing setting and required check, add `ci` (user 2026-12-13)

## Assumptions
- [x] A1 CLI: `ci_protect.py [--root DIR] [--branch NAME] [--apply]`. The default mode is check, `--branch` defaults to `main`, and `gh` runs with cwd `--root`.
- [x] A2 Read: `gh api repos/{owner}/{repo}/branches/<branch>/protection` (gh fills owner/repo from the cwd's remote). Write: `gh api --method PUT repos/{owner}/{repo}/branches/<branch>/protection --input -` with the JSON body on stdin.
- [x] A3 "Protected" (ok) means the GET response lists `ci` as a required status check (in `required_status_checks.contexts` or `.checks[].context`) and `enforce_admins.enabled` is true. Strictness is not part of ok (D3).
- [x] A4 Result line `PROTECT <branch>: ok|missing|applied|unavailable|error`, followed by `REASON <text>` on every result except ok/applied. Exit codes: 0 ok or applied, 1 missing (check mode), 2 error, 3 unavailable.
- [x] A5 gh exits non-zero with `(HTTP 404)` in stderr: not protected -> missing. `(HTTP 403)` with "Upgrade to GitHub Pro" -> unavailable. Any other non-zero exit, gh not on PATH, or stdout that is not a JSON object -> error.
- [x] A6 `--apply` when already ok sends no PUT and prints ok. Otherwise it builds the PUT body from the current protection (none when 404): required checks = existing ones (keeping `app_id`) plus `ci` once; strict = the existing value, false when there was none (D3, never loosened); enforce_admins = true (D2); required_pull_request_reviews, restrictions and the boolean flags (required_linear_history, allow_force_pushes, allow_deletions, required_conversation_resolution, block_creations, lock_branch, allow_fork_syncing) carry over in PUT shape, null/false when absent (D4).
- [x] A7 After the PUT it GETs again. Ok -> `applied`, exit 0. Not ok -> error with `REASON not applied`, exit 2. A 403 plan refusal on the GET in apply mode -> unavailable, no PUT.
- [x] A8 /init-project: a new step after the CI step. When ci.yml exists and the remote is GitHub, it asks the user whether to protect main with `python3 ${CLAUDE_PLUGIN_ROOT}/tools/ci_protect.py --apply`. It runs only on yes. `unavailable` is shown as plain words (private repo on a free plan), not as a failure of /init-project.
- [x] A9 The required check name is the job name `ci` from the generated ci.yml (.github/workflows/ci.yml:9). Not configurable in this ticket.

## Edge cases
- protected with ci + admins -> S1
- not protected (404); protected without ci; ci but enforce_admins off -> S2 (check), S3/S4 (apply)
- existing settings and other checks; ci already listed (no duplicate) -> S4
- already ok on apply (idempotent, no write) -> S5
- private repo on free plan (403) -> S6
- gh missing, other API error, malformed JSON, PUT accepted but not in effect -> S7
- /init-project never offers it, or applies unasked -> S8
- concurrent apply -> ruled out: single user, one admin call
- unauthorized (no admin rights, 403 without the plan message) -> S7 (error)

## Files
budget: 250
- tools/ci_protect.py (new)
- skills/init-project/SKILL.md (offer step)
- README.md (tools usage line next to ci_wait)

## Reuse
- tools/ci_wait.py:16-44 subprocess `gh` with cwd=root, timeout, explicit exit-code handling, OSError -> error -> follow (tools may not import each other)
- tools/ci_wait.py:1,60-98, tools/ci_gen.py:63-175 `WORD <id>: value` + `REASON` + exit codes -> follow
- tools/ghproject.py:39-43 `gh()` raises on any non-zero exit and loses the HTTP status -> pattern only; ci_protect needs stderr to tell 403/404 apart
- no existing 403/404 handling for `gh api` (ci_wait.py:21 is the only stderr match) -> new
- features/test_T109_ci_wait.py:17-81 fake `gh` on PATH with JSON call log and replayed {out, err, code} -> tests reuse; the fake must also log stdin for the PUT body
- features/test_T110_init_project_ci.py:388-392 static SKILL.md assertion -> S8 follows it
- skills/init-project/SKILL.md:13 "offer to ... now" phrasing, :15-19 CI step and commit step -> new step goes between them
- README.md:525-526 ci_gen/ci_wait usage lines -> add ci_protect there

## Dependencies
none

## Scenarios
Scenario: S1 Check passes on a protected main
  Given a fake `gh` whose protection GET returns required check `ci` and `enforce_admins.enabled: true`
  When `ci_protect.py` runs
  Then it prints `PROTECT main: ok`, exits 0, and makes no PUT
  Fails if: exit not 0, no ok line, or any write call

Scenario: S2 Check reports what is missing without writing
  Given three setups: the GET fails with `(HTTP 404)` "Branch not protected"; the GET lists only `lint`; the GET lists `ci` but `enforce_admins.enabled: false`
  When `ci_protect.py` runs on each
  Then each prints `PROTECT main: missing` and a `REASON` line, exits 1, and makes no PUT
  Fails if: exit 0 on any setup, no REASON, or a PUT in check mode

Scenario: S3 Apply protects an unprotected main
  Given the first GET fails with `(HTTP 404)`, and the GET after the PUT returns `ci` required with enforce_admins on
  When `ci_protect.py --apply` runs
  Then it sends one PUT to `.../branches/main/protection` whose body requires `ci`, has `enforce_admins: true` and `strict: false`, then prints `PROTECT main: applied` and exits 0
  Fails if: no PUT, `ci` missing from the body, enforce_admins not true, strict true, or applied without the re-check

Scenario: S4 Apply keeps existing protection and adds ci once
  Given a GET returning required check `lint` (app_id 15368), strict true, 1 required approving review and required_linear_history true; and a second setup listing `ci` with enforce_admins off
  When `ci_protect.py --apply` runs on each
  Then the first PUT body requires both `lint` (app_id kept) and `ci`, keeps strict true, 1 approving review and linear history, with enforce_admins true; the second PUT body lists `ci` exactly once with enforce_admins true
  Fails if: an existing setting or check is dropped or changed, `ci` is duplicated, or enforce_admins is not true

Scenario: S5 Apply on an already protected main writes nothing
  Given a GET that is ok as in S1
  When `ci_protect.py --apply` runs
  Then it prints `PROTECT main: ok`, exits 0, and makes no PUT
  Fails if: a PUT is sent or exit not 0

Scenario: S6 Free private repo reports unavailable
  Given the GET fails with exit 1 and stderr `gh: Upgrade to GitHub Pro or make this repository public to enable this feature. (HTTP 403)`
  When `ci_protect.py` and `ci_protect.py --apply` run
  Then each prints `PROTECT main: unavailable` and a `REASON` naming the plan limit, exits 3, and makes no PUT
  Fails if: exit 0/1/2, no REASON, or a PUT is attempted

Scenario: S7 gh failures are errors, never ok
  Given four setups: `gh` not on PATH; the GET fails with `(HTTP 500)`; the GET returns `not json`; under `--apply`, the PUT succeeds but the GET after it still lacks `ci`
  When `ci_protect.py` (with `--apply` on the last) runs on each
  Then each prints `PROTECT main: error` and a `REASON` line and exits 2
  Fails if: any setup exits 0, 1 or 3, prints ok/applied, or crashes with a traceback

Scenario: S8 /init-project offers protection and applies only on yes
  Given skills/init-project/SKILL.md
  When it is read
  Then a step after the ci.yml step asks the user before running `tools/ci_protect.py --apply`, and mentions the `unavailable` result
  Fails if: no step references ci_protect.py, it runs without asking, or it comes before the ci.yml step

## Base validation
TEST SHA: ad783fbd56e9d5487b05a02afe949c200576e9dc
TESTS: features/test_T111_ci_protect.py
RESULT S1: fail   (base; expected: exit not 0, no ok line, or any write call; tools/ci_protect.py absent)
RESULT S2: fail   (base; expected: exit 0 on any setup, no REASON, or a PUT in check mode; tool absent)
RESULT S3: fail   (base; expected: no PUT, ci missing from body, enforce_admins not true, strict true, or no re-check; tool absent)
RESULT S4: fail   (base; expected: existing setting/check dropped, ci duplicated, or enforce_admins not true; tool absent)
RESULT S5: fail   (base; expected: a PUT is sent or exit not 0; tool absent)
RESULT S6: fail   (base; expected: exit 0/1/2, no REASON, or a PUT attempted; tool absent)
RESULT S7: fail   (base; expected: exit 0/1/3, ok/applied printed, or traceback; tool absent)
RESULT S8: fail   (base; expected: no step references ci_protect.py)
TEST SHA: a84c77925bb7db2cabe2c12ab833d623764eef56
TESTS: features/test_T111_ci_protect.py
RESULT S1: fail   (base, after stdin=DEVNULL fix in run_tool; tool absent)
RESULT S2: fail   (base; tool absent)
RESULT S3: fail   (base; tool absent)
RESULT S4: fail   (base; tool absent)
RESULT S5: fail   (base; tool absent)
RESULT S6: fail   (base; tool absent)
RESULT S7: fail   (base; tool absent)
RESULT S8: fail   (base; no step references ci_protect.py)

## Build notes
Least sure about:
- tools/ci_protect.py:build_body: PUT uses `checks` only (no `contexts`) and omits null app_id; real GitHub acceptance is unproven until the live apply (needs public repo, D1).
- tools/ci_protect.py:main: a 404 on the re-check GET is treated as empty protection (-> error not applied).
Live apply and 0007 E3 proof: pending the user making the repo public.

## Verify 2026-12-13
GUARD: 0 fail, 0 warn
CHANGED: README.md skills/init-project/SKILL.md tools/ci_protect.py
RESULT S1: pass
RESULT S2: pass
RESULT S3: pass
RESULT S4: pass
RESULT S5: pass
RESULT S6: pass
RESULT S7: pass
RESULT S8: pass
RUN test: pass
RUN lint: pass
RUN features: pass
SMOKE: not configured (add `smoke:` to .claude/verify-harness.yaml)
CHECKS: sast/boundaries/dupes/mutate all empty in harness; skipped.
SECURITY (risk: io): tools/ci_protect.py reviewed; gh called with arg list (no shell), 60s timeout, no secrets, errors truncated. No issues.
BREAK repo not found or inaccessible reported as missing (every 404 treated as Missing) -> T138

## Review
- tools/ci_protect.py:94-109 build_body - PUT shape is proven only against the fake gh; first live apply (after the repo goes public, D1) is the real test of `checks` without `contexts`
- tools/ci_protect.py:35 every 404 is "missing"; a wrong or unreachable repo looks unprotected in check mode -> T138
- tools/ci_protect.py:37 unavailable relies on GitHub's exact "Upgrade to GitHub Pro" wording; a changed message falls through to error (exit 2, safe)
- skills/init-project/SKILL.md:18 new step 7 asks before applying; later steps renumbered
- 0007 E3 (direct `gh pr merge` refused) still unproven: needs the repo public, then `ci_protect.py --apply` here
