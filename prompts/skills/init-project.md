---
name: init-project
description: Scaffold the docs/features/harness layout in a repo (product.md, architecture.md, STATUS.md, epics, tickets, decisions, verify-harness). Use for /init-project.
claude:
  disable-model-invocation: true
---
# /init-project
1. Refuse to overwrite: skip any file that exists, list what was skipped. Re-running on a set-up repo is how an existing repo gets steps it is missing (e.g. the GitHub board).
2. Copy `${CLAUDE_PLUGIN_ROOT}/templates/` into the repo: `docs/{product.md,architecture.md,design.md,STATUS.md}`, `docs/{epics,tickets,decisions,site}/.gitkeep`, `features/.gitkeep`, `.claude/verify-harness.yaml`, `.claude/verify-harness.local.yaml`, and `CLAUDE.md` (only if absent). Not `templates/{ticket,backlog,epic}.md`; /ticket and /roadmap read those from the plugin.
3. Append `.claude/verify-harness.local.yaml` and `.claude/workflow-state/` to `.gitignore`.
4. Ask (one at a time) for: product vision/users/constraints -> `docs/product.md`; layers, invariants, past "don't"s -> `docs/architecture.md` (existing repo: draft it from a quick `explore` pass, then confirm); stack run/test/lint commands -> `CLAUDE.md` and harness `verbs`; available scanners (semgrep, import linter, jscpd) -> harness `checks`.
5. **Runtime checks** (re-running adds whatever is missing; show the harness diff before writing):
   - Harness keys from the template that the repo's `.claude/verify-harness.yaml` lacks: add them with their template comments, keep existing values.
   - Playwright in `package.json`: copy `${CLAUDE_PLUGIN_ROOT}/templates/e2e/console-guard.ts` into its `testDir` (from `playwright.config.*`), set `e2e_fixture` to that path, and say existing specs must import `test` from it: offer to make that one-line import change now, then run the e2e suite. Errors it reveals are real; list them verbatim, don't allowlist them.
   - A built web app (a `build` script plus a preview/serve command): fill `smoke:` (build, preview with `{port}`, port, paths, a `ready` selector if there's an obvious root element) and `ports:` with every port the test runners' servers use. Suggest `reuseExistingServer: false` for any Playwright webServer that serves a build.
6. **CI**: once the harness `verbs` are filled, run `${CLAUDE_PLUGIN_ROOT}/bin/wf ci-gen --vendor`. It writes `.github/workflows/ci.yml` (setup and install steps from the root manifests) and vendors the runner into `.claude/wf/`. Then run `python3 .claude/wf/prepush.py --install` (git pre-push hook: test lock + done gate before CI) and report its `PREPUSH hook:` line; `kept (existing pre-push hook)` is one line, not a failure.
   - Result `hand-written` (exit 2): the repo's own ci.yml. Ask the user before rerunning with `--force`; never replace it unasked.
   - No verbs yet (exit 2): say CI is generated once verbs exist; rerun /init-project then.
7. **Protect main**: when `ci.yml` exists and `origin` is GitHub, ask the user whether to require the `ci` check on main (nobody merges without it, admins included). Run `${CLAUDE_PLUGIN_ROOT}/bin/wf ci-protect --apply` only on yes. `ok`/`applied`: say so. `unavailable`: say in plain words that a private repo on a free plan cannot have branch protection (make it public or upgrade); not a failure of /init-project.
8. **GitHub Project board**: if `origin` is a GitHub repo, run `${CLAUDE_PLUGIN_ROOT}/bin/wf ghproject --init`. It creates a project named after the repo, links it, sets the Status columns (Backlog, Ticketing, Ready, Building, Verifying, Done, Stuck), adds a Board view and a `needs-you` label, writes `.claude/github-project.json`, and creates one issue per backlog row/ticket. Safe to re-run on a repo that already has tickets. No `origin` yet: say /ship sets the board up when it creates the repo. Show the project URL.
9. Commit: `chore: init workflow scaffolding` (include `.claude/wf/` and `.github/workflows/ci.yml`). Next: `/design` to think the idea through as a front-end mockup, then `/roadmap <artifact link>`, then `/ticket` (deep-tier sessions).
