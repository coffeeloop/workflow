# Workflow

Workflow is a Claude Code plugin for controlled software work.
The plugin uses tickets, acceptance tests, phase commands, and hooks.
It keeps the required context small.
It also detects test changes, unsafe actions, missing dependencies, and repeated failures.

## Contents

- [Map](#map)
- [Requirements](#requirements)
- [Install](#install)
- [Initialize a Project](#initialize-a-project)
- [Workflow](#workflow)
- [Model Tiers](#model-tiers)
- [Ticket Format](#ticket-format)
- [Status and Handoffs](#status-and-handoffs)
- [Ledger and Retro](#ledger-and-retro)
- [Verification](#verification)
- [Hooks and Guards](#hooks-and-guards)
- [Tools](#tools)
- [Repository Structure](#repository-structure)
- [Test the Plugin](#test-the-plugin)
- [Conventions](#conventions)

## Map

Each ticket runs in one session.
`docs/backlog.md` hands work from `/roadmap` to `/ticket`.
After that, the ticket file is the only handoff between steps.
You take part in `/design`, `/roadmap`, and `/ticket`.
Once /ticket has validated a ticket, the session builds, verifies, and ships it.
Each automatic step is a subagent with a fresh context and its own model, so you never clear the session or switch models between steps.
Hooks run under every session and every subagent.

```mermaid
flowchart LR
    D["/design<br/><i>with you</i><br/>front-end mockup"] -->|artifact link| R["/roadmap<br/><i>Opus</i><br/>design.md + backlog + epics"]
    R -->|"writes (hook: design approved first)"| BL[("docs/backlog.md<br/>ordered tickets")]
    BL -->|next planned row| T["/ticket<br/><i>Opus, with you</i><br/>draft → ready"]
    T -->|you approve| P

    subgraph P["/build pipeline · same session, no /clear"]
        direction LR
        BU(["builder · Sonnet<br/>ready → verifying"]) --> V(["verifier · Sonnet<br/>guard, tests, full logs,<br/>built-site smoke, checks,<br/>security (risk tickets)"])
        V -->|pass| BR(["breaker · Sonnet<br/>advisory edge-case probes<br/>BREAK → backlog row"])
        V -->|"fail (max 3 rounds)"| BU
    end

    BR -->|"pass: ## Review, done gate,<br/>screenshot look for ui tickets"| S["/ship<br/>PR with review list,<br/>merge, changelog, pull main"]
    S -->|"/clear, then"| T

    T -.->|split adds a row| BL
    R -->|records, you approve| DS[("docs/design.md<br/>screens SC1..n")]
    DS -.->|"ui tickets name SCn;<br/>look compares mockup"| P
    T -.spawns.-> EX(["explore · Haiku<br/>finds reuse candidates"])
    T -.spawns.-> BV(["base-validator · Sonnet<br/>commits failing tests"])

    P -->|"[CLARIFICATION NEEDED]<br/>or [BLOCKED]"| T
    P -->|same failure after a /ticket fix| ST{{"status: stuck<br/>only you clear it"}}
```

The pipeline and `/wrap` run `tools/render_status.py`, which writes `docs/STATUS.md` and `docs/site/`.
Run `/init-project` one time for each repository.

| Hook | When | What it does |
| --- | --- | --- |
| `hooks/session_start.py` | SessionStart | Loads `docs/STATUS.md`. After compaction, it adds the active ticket constraints and architecture rules again. |
| `hooks/pre_tool.py` | Before a tool call | Locks acceptance tests after `ready`. Protects `stuck` status. Refuses a new backlog or epic until `docs/design.md` is approved. Blocks or asks before unsafe actions. Checks new dependencies. Refuses a ticket-branch push until the ledger is committed. Logs every intervention for the ledger. |
| `hooks/post_tool.py` | After a tool call | Records `[BLOCKED]` after the third identical failure. Refuses `ready` without approved assumptions and a `TEST SHA`. |
| `hooks/require-handoff.sh` | PreCompact | Blocks a manual compaction if `docs/STATUS.md` is older than 15 minutes. |
| `hooks/bg-handoff.sh` | SessionEnd on `/clear` | Writes a backup resume note with Haiku if `/wrap` did not run. |

## Requirements

Install these items before you use the plugin:

- Claude Code
- Git
- Python 3
- `jq`

The verify harness may require the test tools of the target project.
Examples include pytest, Jest, Vitest, Go test, Cargo test, and similar tools.
Optional security and quality tools use the `checks` section in `.claude/verify-harness.yaml`.

## Install

### Install as a Claude Code Plugin

Add the repository as a local or marketplace plugin.
Use the Claude Code plugin mechanism that applies to your installation.
The plugin provides these components:

- Slash commands under `skills/`
- Agents under `agents/`
- Tool hooks under `hooks/`
- Shared tools under `tools/`
- Project templates under `templates/`

### Configure a Claude Code Home

Run the repository installer from the repository root:

```bash
./install.sh
```

The installer does these actions:

1. Links `~/.claude/CLAUDE.md` to this repository's `CLAUDE.md`.
2. Merges `sonnet` and `medium effort` into `~/.claude/settings.json`.
3. Keeps a timestamped backup of an existing Claude Code file.

The installer requires `~/.claude/settings.json` to exist.
Do not run the installer if you use a separate Claude Code configuration.
Make the configuration changes manually.

### Run tools without Claude Code

`bin/wf install` symlinks the launcher to `~/.local/bin/wf` (`--prefix DIR` for another place). Then `wf <verb> [args]` runs `tools/<verb>.py` from that clone, from any directory; `wf` lists the verbs.

## Initialize a Project

Open a target repository in Claude Code.
Start a new session.
Run:

```text
/init-project
```

The command copies project templates into the target repository.
It creates or updates these items:

```text
docs/product.md
docs/architecture.md
docs/design.md
docs/STATUS.md
docs/epics/
docs/tickets/
docs/decisions/
docs/site/
features/
.claude/verify-harness.yaml
.claude/verify-harness.local.yaml
CLAUDE.md
.gitignore
```

The command does not create `docs/backlog.md`.
`/roadmap` creates it.

The command skips files that already exist.
It does not overwrite existing project content.
You must provide this information:

- Product vision
- Target users
- Product constraints
- Architecture layers
- Architecture invariants
- Forbidden implementation patterns
- Test commands
- Lint commands
- Type-check commands
- Optional scanner commands

Commit the initialized structure after the command completes.

## Workflow

The workflow uses one ticket for one change.
Each ticket must have observable acceptance scenarios.
The ticket controls the build scope.

### Phase 1: Design the Front End

Run Claude Code's `/design` skill.
Think the idea through as a front-end mockup that meets your users' needs.
Iterate on the artboards until you are happy with them.
Keep the artifact link.

### Phase 2: Plan the Roadmap

Run:

```text
/roadmap <artifact link>
```

The command does these actions:

1. Reads the mockup and records it in `docs/design.md`: users and needs, one `SC<n>` id for each screen, flows, decisions, and out of scope.
   You approve the file, and the command sets `status: approved`.
   A hook refuses a new `docs/backlog.md` or epic file until then.
   A project without a UI uses `mockup: none` and records only the users and needs.
2. Reads the design, product, architecture, and decisions, then sizes the vision.
3. Proposes an ordered ticket list.
4. Writes `docs/backlog.md` after your approval.
5. For a large vision, also writes one `docs/epics/E<nn>-<slug>.md` for each journey group.
6. Commits the roadmap.

A small vision has one user journey and about six tickets or fewer.
It gets only `docs/backlog.md`.
A large vision has several independent journeys or more tickets.
It gets epics, and `docs/backlog.md` also indexes them.

A ticket that changes what the user sees names its `SC<n>` screens in its goal.
Every screen is covered by a ticket or listed as out of scope.
Each backlog row has an id, slug, one-line goal, epic, dependencies, line estimate, layers, and status.
The roadmap does not contain scenarios, assumptions, or tests.
`/ticket` writes those.
Run `/roadmap` again to revise the backlog.
It appends new rows and never renumbers existing rows.

### Phase 3: Create a Ticket

Run:

```text
/ticket
```

Without an argument, the command takes the first `planned` backlog row with completed dependencies. `/ticket --queue` stops once the ticket is ready and queues it (`wf enqueue`); `/autorun` then ships queued tickets with `wf run` and `wf ship`, parking any that need you.
Run `/ticket T003` to choose a row.
The command does these actions:

1. Starts a `feat/T<nnn>-<slug>` branch from an up-to-date `main`.
2. Interviews you for testable outcomes.
3. Finds existing code that can be reused.
4. Writes `docs/tickets/T<nnn>-<slug>.md`.
5. Creates acceptance tests.
6. Runs the tests on the base commit.
7. Commits the acceptance tests.
8. Records the test SHA and test paths.
9. Sets the backlog row to `ticketed`.

If a ticket exceeds its line budget, the command splits it.
It adds the new row to `docs/backlog.md`.

Claude ticks its own assumptions.
The ticket becomes `ready` once every scenario fails on base, with no question.
Only `[CLARIFICATION NEEDED]`, `[BLOCKED]` or a base-validation mismatch stops for you.
Running `/ticket` is also your approval to merge: the session then builds, verifies, and ships the ticket.
To revise an existing ticket, run:

```text
/ticket T001
```

Use this command to answer `[CLARIFICATION NEEDED]` items.
Use this command to revise a ticket after `[BLOCKED]`.

### Phase 4: Build, Verify, and Ship (automatic)

You do not run a command for this phase.
Once `/ticket` marks a ticket ready, the same session runs `/build T001`.
Run `/build T001` yourself only to resume a ticket.
The pipeline starts at the step that matches the ticket status.

The pipeline requires a `ready`, `building`, or `verifying` ticket.
It also requires the ticket dependencies to be done.
The main session only coordinates.
It passes paths and result lines between the agents, never an agent's reasoning.

1. **Builder** (Sonnet, fresh context).
   It reads only the ticket, architecture, and planned files.
   It reuses existing helpers, implements the scenarios, runs narrow tests first, then the full suite and lint.
   It records uncertain areas under `## Build notes` and sets the status to `verifying`.
2. **Verifier** (Sonnet, fresh context).
   It never sees the builder's reasoning.
   It runs the diff guard, then every test, lint, and type-check command through `tools/run_verb.py`, which keeps the full log.
   An error line in a passing run (a browser `console.error`, a dev server's 504) fails verify; it is never a note.
   It builds the app and loads the built site in a browser with `tools/smoke.py`, if `smoke:` is configured.
   For a ticket with `risk:`, it reviews the diff against the security checklist; a concrete issue fails verify.
   It runs the configured `checks` and writes `RESULT`, `RUN`, `SMOKE`, and `SHOT` lines under `## Verify <date>`.
3. **Breaker** (Sonnet, fresh context, advisory).
   It probes edge cases that the acceptance tests miss.
   Each `BREAK` becomes a backlog row via `tools/backlog.py add` (`-> T<nnn>` in the ticket); it never blocks (decision 0002).
4. **Fix rounds.**
   Only a failed verify sends the failure lines back to a new builder.
   After `max_fix_rounds` (default 3), the pipeline stops and shows you the failures.
5. **Pass.**
   The pipeline writes a risk-ranked `## Review` list of `file:line` items to the ticket.
   It runs the done gate (`tools/gate.py`). A hook runs it again when the ticket is set to `done` and sets the status back if it fails.
   The gate refuses `done` without fresh test and smoke evidence, while the Review or Verify reports an error, or while it leaves something to check that has no backlog row.
   For a ticket with `ui: true`, it shows you the smoke screenshot and asks "Looks right?" before merging.
   It sets the ticket and backlog row to `done`.
   With `auto_ship: true` (the default), it runs `/ship`.
   The pull request description contains the goal, the review list, and the scenario results.

The pipeline stops and asks you in the same session when:

- A scenario is unclear (`[CLARIFICATION NEEDED]`).
- The same test failure occurs three times in one agent (`[BLOCKED]`).
- A ticket becomes `stuck`.

Answer with `/ticket T001`.
After the fix, the pipeline continues.

After a ticket ships, run `/clear` and then `/ticket` for the next row.
Skills cannot clear the context themselves.
The session-start hook reloads `docs/STATUS.md` after `/clear`.

Set `auto_ship: false` in `.claude/verify-harness.yaml` to stop at `done` and run `/ship` yourself.

### Ship manually

Run:

```text
/ship
```

The command runs the tests and lint checks.
It commits uncommitted work.
It merges the branch into `main` through a pull request.
It pulls `main` back to the local repository.
In a plugin repository, it increases the patch version and updates the installed plugin.

## Model Tiers

Prompts never name a model. A role or skill source in `prompts/` sets `tier: deep | standard | fast` (and optionally
`effort: low | medium | high`); `.workflow/models.yaml` maps each tier to a model per host:

```yaml
claude:
  deep: opus
  standard: sonnet
  fast: haiku
```

`wf gen --host <h>` writes the mapped model into the generated agent and skill files, and `wf host-run` passes it to the
host (`--model` for Claude, `-m` for Codex). A project can add its own `.workflow/models.yaml`; its entries win. A host
or tier with no entry runs on the host's default model. `wf gen` refuses any vendor model name inside `prompts/`, so
moving to another vendor means editing one file. Decision 0009 D1.

## Ticket Format

Tickets use Markdown and YAML frontmatter.
A ticket has this format:

```markdown
---
id: T001
epic: E01
status: draft
depends_on: []
risk: [auth, input]
---
```

Use these required sections:

- `## Goal`
- `## Out of scope`
- `## Design input` (when the harness sets `design_input: required`)
- `## Assumptions`
- `## Edge cases`
- `## Files`
- `## Reuse`
- `## Dependencies`
- `## Scenarios`

The `Goal` section defines the observable result.
The `Out of scope` section prevents scope expansion.
The `Design input` section holds the user's answers to anything the goal leaves undefined, each marked `(user <date>)`, or `DESIGN INPUT: none (<reason>)`.
The `Assumptions` section lists unchecked decisions.
The `Edge cases` section identifies failure modes.
The `Files` section lists expected source files and a line budget.
The `Reuse` section records existing code to use or extend.
The `Dependencies` section records justified package dependencies.
The `Scenarios` section defines acceptance behavior.
Write one scenario with this structure:

```markdown
Scenario: S1 valid login
  Given a registered user
  When the user sends valid credentials
  Then the system returns an authenticated session
  Fails if: invalid credentials are accepted
```

Scenario titles describe behavior.
Do not describe an implementation detail.
Ticket frontmatter uses these statuses:

| Status | Meaning |
| --- | --- |
| `draft` | The ticket is not approved. |
| `ready` | Design input is answered, assumptions are ticked, and tests fail on base. |
| `building` | The builder agent is working, or a fix round is due. |
| `verifying` | The verifier and review agents are checking the change. |
| `done` | Verification passed; the change is shipped or ready for `/ship`. |
| `stuck` | The same failure returned after a ticket fix. |

A ticket can set these risk values:

- `auth`
- `input`
- `io`
- `serialization`
- `crypto`
- `migration`

The builder applies a security checklist to risk areas, and the review list ranks them first.

## Status and Handoffs

The source of workflow state is `docs/STATUS.md`.
The status board is generated from tickets and epics.
Do not edit the board region by hand.
The pipeline runs `/wrap` when it stops or ships.
Run it yourself before a manual `/clear` or compact:

```text
/wrap
```

The command does these actions:

1. Commits work at a green point.
2. Updates the active ticket status and clarification items.
3. Writes the resume note in `docs/STATUS.md`.
4. Renders the board region, `docs/site/status.html`, and one HTML page for each ticket.

The session-start hook restores `docs/STATUS.md` after startup and `/clear`.
After compact, it restores the active ticket constraints and architecture rules.

## Verification

The repository provides these verification tools.

### Diff Guard

Run the diff guard with a ticket:

```bash
python3 tools/guard_diff.py docs/tickets/T001-x.md
python3 tools/guard_diff.py --base origin/main   # CI: guard every ticket base-validated in the PR
```

The diff guard compares the worktree with the ticket's `TEST SHA`.
It fails on these conditions:

- Acceptance test changes
- Removed assertions
- Added skip or only markers
- Deleted test files
- Mocks that target changed code
- A changed e2e console guard, or an acceptance spec that imports `test` from `@playwright/test` instead of the guard

It warns on these conditions:

- Files outside the ticket's `## Files` section
- A changed-line count above the ticket budget

The command prints a `CHANGED:` list.
Use this list for optional changed-file checks.

### Status Renderer

Run the status renderer:

```bash
python3 tools/render_status.py .
```

The renderer requires `docs/tickets/`.
It updates:

- `docs/STATUS.md`
- `docs/site/status.html`
- `docs/site/<ticket>.html`
- The repo's GitHub Project board, if one is set up

### GitHub Project Board

Each repository gets one GitHub Project board, so you can watch progress on GitHub.
`/init-project` creates it when the repository has a GitHub `origin`.
`/ship` creates it when it creates the GitHub repository.
For a repository that already uses the workflow, run `/init-project` again.
It skips existing files and only adds the board.

The board has these parts:

- One GitHub issue for each backlog row or ticket, titled `T001: <goal>`.
- A Board view with one column for each stage: Backlog, Ticketing, Ready, Building, Verifying, Done, Stuck.
- A `needs-you` label while the ticket has an open `[CLARIFICATION NEEDED]` or `[BLOCKED]` marker.
- `Closes #<issue>` in the pull request, so the issue closes and links to the code when it ships.

`tools/ghproject.py` syncs the board each time `render_status.py` runs.
It only calls GitHub for cards that changed.
A failed sync never stops the workflow; it retries on the next render.
A ticket's GitHub issue is its record, and `docs/tickets/*.md` is the local copy.
Edits made on the issue are pulled back into `docs/tickets/` with `ghproject.py --pull`.
Edits to `status:` or to the `TEST SHA` and `TESTS` lines on GitHub are refused; those fields stay local.
`.claude/github-project.json` stores the project and issue numbers; commit it.
Set `WF_NO_GITHUB=1` to turn the sync off.

### Full Logs and Error Lines

```bash
python3 tools/run_verb.py e2e --ticket T001
```

`run_verb.py` runs one harness verb and keeps the whole output in `.claude/workflow-state/logs/`.
It prints the tail and every error-looking line verbatim.
A passing run with error lines is `unmatched`, which fails verify.
It refuses to run while a harness `ports:` port already has a server listening, so a stale server can't answer for the code under test.

### Console Guard

`templates/e2e/console-guard.ts` is a Playwright fixture.
Every e2e spec imports `test` from it.
A test fails on any browser `console.error`, uncaught page error, or script served as HTML.
One test that is about error handling can expect a specific error with `test.use({ expectConsole: [/message/] })`.
Project-wide exceptions go in the harness `console_allow`, only through `/ticket` with your approval.
The guard is locked like the acceptance tests.

### Built-Site Smoke

```bash
python3 tools/smoke.py --ticket T001
```

`smoke.py` builds the app, serves the built output, and loads each `smoke.paths` page in headless Chromium using the project's own Playwright.
It fails on console errors, page errors, failed requests, HTTP errors, and scripts served as HTML.
It saves a screenshot per page to `.claude/workflow-state/shots/`.
Production-only failures (worker and wasm bundling, dynamic imports, env vars, base paths) show up here and nowhere else.

### Done Gate

```bash
python3 tools/gate.py docs/tickets/T001-x.md
```

In CI, `python3 tools/gate.py --base <PR base sha>` gates every ticket the PR sets to `done`, judged on CI's own `ci-<verb>.json` records. It skips smoke and prints `SKIP T<nnn>: smoke (local gate only)`.
The gate prints one `REASON` line per problem.
A Review or Verify line that reports an error must be fixed, or marked `[accepted by user <date>]` by you.
A line that leaves something to check must end with `-> T<nnn>`, a row in `docs/backlog.md`.

### Verification Harness

Configure project commands in `.claude/verify-harness.yaml`.

After changing `verbs`, regenerate the CI workflow with `python3 tools/ci_gen.py` (`--check` reports drift).

A pre-push git hook runs the test lock and the done gate (on local `T<nnn>-<verb>.json` records) before CI: `python3 tools/prepush.py --install` (/init-project does it; an existing pre-push hook is kept; `--no-verify` skips it).
/ship waits for PR checks with `python3 tools/ci_wait.py <pr>` and merges only when it exits 0 (1 fail, 2 error, 3 timeout).
`python3 tools/ci_protect.py [--branch main] [--apply]` checks that main requires the `ci` check (admins included); `--apply` turns it on, keeping existing settings (exit 0 ok/applied, 1 missing, 2 error, 3 unavailable on a free private repo).

```yaml
verbs: {}
fixtures: {}
cleanup: []
checks:
  sast: ""
  boundaries: ""
  dupes: ""
  mutate: ""
ports: []
e2e_fixture: ""
console_allow: []
smoke: {}        # build, preview ({port}), port, paths, ready, settle_ms
gate_verbs: []   # default: test and e2e
ui_review: ask
auto_ship: true
max_fix_rounds: 3
```

Use `verbs` for named test commands.
Use `fixtures` for test data.
Use `cleanup` for cleanup commands.
Use `checks` for optional changed-file checks.
Use `ports` for every port the test runners' servers use.
Use `e2e_fixture` for the console guard path, and `smoke` for the built-site smoke.
Use `ui_review: off` to skip the screenshot question for `ui: true` tickets.
Run `/init-project` again in an existing repo to add missing harness keys and install the console guard.
Use `auto_ship` to merge after a passing verify (`false` stops at `done`).
Use `max_fix_rounds` to limit builder retries after a failed verify.
Use `.claude/verify-harness.local.yaml` for local or secret configuration.
Do not commit local configuration.
The `{files}` value expands to changed source files.
The verify phase passes this value to each configured check.

## Ledger and Retro

`docs/ledger.jsonl` is the project's telemetry, committed with the code.
`tools/ledger.py` builds it from Claude Code's own session files in `~/.claude/projects/`.
It is a script, so it costs no tokens.
`/ship` runs it, and a hook refuses to push a ticket branch until the ledger is committed.

Each line is one JSON record with a unique `key`:

| Kind | One line per | Fields |
| --- | --- | --- |
| `run` | Session or subagent, step, and ticket | agent, model, step, ticket, tokens (input, output, cache write, cache read), API calls, tool calls, start and end, result and message |
| `event` | Hook intervention | event (`test_lock`, `action_deny`, `dep_deny`, `design_missing`, `ask`, `blocked`, `stuck`, `reset`), tool, ticket, message |
| `ticket` | Ticket file | scenarios passing, fix rounds, breaker BREAKs, clarifications, blocks, off-plan edits |
| `ship` | Shipped ticket | commit, branch, files and lines changed versus the budget |
| `estimate` | Ticket | the same API calls replayed as one plain Opus session, priced |
| `replay` | Sampled real re-run | plain Claude's cost, turns, diff, and whether the acceptance tests passed |

Claude Code deletes old session files after a while.
The ledger keeps lines whose session file is gone, so the history stays complete.

`docs/RETRO.md` is generated from the ledger.
It shows project totals, tokens by step, problems controlled, and one row per ticket.
Dollar figures are API-equivalent list prices from `tools/prices.json`.
Override them in `.claude/prices.json`.
They are not a subscription bill.

Run `/retro` to ask questions about the ledger.
A Sonnet agent answers from `docs/RETRO.md`; scripts compute every number.
Run `/retro replay` to measure plain Claude on one shipped ticket:

1. It picks the median-cost done ticket, or the ticket you name.
2. It asks you first, with a dollar cap.
3. It checks out the commit before the ticket's acceptance tests in a throwaway worktree.
4. It runs `claude -p` on Opus with the workflow plugin off, using the ticket's goal, assumptions, and scenarios as the request.
5. It copies in the acceptance tests and runs them against plain Claude's result.
6. It records a `replay` line, and `/retro` extrapolates the measured ratio to the whole project.

The `estimate` line is free but assumes the same work.
A replay costs real tokens but measures what plain Claude actually does, including whether its result passes the tests.

## Hooks and Guards

The plugin installs hooks for tool calls and session transitions.

### Test Guard

Acceptance tests are read-only in these states:

- `building`
- `verifying`
- `stuck`

The guard denies direct writes to these tests.
It also denies shell commands that modify locked test files.
Use `/ticket T001` when an acceptance test is wrong.
Do not change the test during implementation.

### Design Gate

The design gate denies a write that creates `docs/backlog.md` or a `docs/epics/E*.md` file until `docs/design.md` has `status: approved`.
It covers file writes and shell commands.
It does not affect edits to a backlog or epic that already exists, so `/ticket` and `/build` keep updating rows.
It applies only to a repository initialized for Workflow.

### Action Guard

The action guard blocks recursive deletion outside the repository.
It denies force push operations.
It asks for approval before:

- A push to `main` or `master`
- A hard reset
- A destructive database migration
- A direct secrets-file read
- A download piped to a shell

The guard does not provide access to secrets.

### Dependency Guard

The dependency guard checks package existence before installation.
It denies an unknown package name.
It requires a ticket dependency entry.
It asks for approval before a justified package install.
Requirement files and bare package installs remain allowed.
The exact behavior depends on whether the repository is initialized for Workflow.

### Loop Detection

The loop detector fingerprints test failures.
It ignores timings and temporary addresses.
After three matching failures in one session or subagent, it:

1. Appends `[BLOCKED]` to the ticket.
2. Records a fingerprint.
3. Stops further build actions.

Each builder and verifier agent has its own count.
If the same failure returns in a later builder after `/ticket`, the ticket becomes `stuck`.
Only the user can change `stuck` status.

### Compaction Guard

The plugin blocks a manual compaction if `docs/STATUS.md` is older than 15 minutes.
It does not block automatic compaction.
Run `/wrap` before the compact operation.

## `/audit`

`/audit` runs on demand only; no hook, pipeline step, `/wrap` or `/autorun` starts it.
It runs `tools/audit.py`, has the `explore` agent survey hotspots and layer breaches, and ranks every finding P0 to P3 with `file:line`.
P2/P3 findings go straight into `docs/backlog.md` as `(audit <date>)` rows through `tools/backlog.py add --source`.
P0/P1 findings are proposed one at a time; approved ones are placed ahead of the other planned rows (`--first`).
The record is `docs/AUDIT.md`.

## Tools

The repository has these main components:

| Path | Purpose |
| --- | --- |
| `skills/` | Slash-command instructions |
| `agents/` | Builder, verifier, breaker, base-validator, retro, and read-only explore agents |
| `hooks/` | Tool guards and session hooks |
| `tools/backlog.py` | Turns an advisory finding into a backlog row |
| `tools/audit.py` | Structural metrics and findings for `/audit` (`docs/AUDIT.md`) |
| `tools/guard_diff.py` | Diff and test-theater guard |
| `tools/run_verb.py` | Runs a harness verb with its full log; error lines in a passing run fail |
| `tools/smoke.py`, `tools/smoke.mjs` | Builds and loads the built site in a browser; screenshots |
| `tools/gate.py` | Done gate: runtime evidence, no untriaged errors |
| `tools/render_status.py` | Status board and HTML renderer |
| `tools/ghproject.py` | GitHub Project board setup and sync |
| `tools/ledger.py` | Token ledger and `docs/RETRO.md` from session files |
| `tools/replay.py` | Sampled plain-Claude re-run for `/retro replay` |
| `tools/prices.json` | API list prices used for dollar figures |
| `tools/wflib.py`, `tools/wfcore/` | Ticket parser and shared hook functions (wflib re-exports the wfcore modules) |
| `templates/` | Project, ticket, backlog, and epic templates, and the e2e console guard |
| `tests/` | Plugin unit tests |

The Python tools use the standard library.
They do not require third-party Python packages.

## Repository Structure

```text
.claude-plugin/
  marketplace.json
  plugin.json
agents/
hooks/
skills/
templates/
tests/
tools/
install.sh
CLAUDE.md
```

## Test the Plugin

Run the unit tests from the repository root:

```bash
python3 -m unittest discover tests
```

Run one test module:

```bash
python3 -m unittest tests.test_hooks
python3 -m unittest tests.test_guard_diff
python3 -m unittest tests.test_render
```

The hook tests use temporary Git repositories.
They do not modify the plugin repository.
No third-party Python dependencies are required for the test suite.

## Conventions

- Use one ticket for one change.
- Keep acceptance tests in `features/`.
- Keep test paths in the ticket's `## Base validation` section.
- Keep source changes in the ticket's `## Files` list.
- Keep the ticket line budget near 400 lines unless the change requires more.
- Use one session per ticket; run `/clear` after it ships.
- Run `/wrap` before a manual `/clear` or compact.
- Let `/wrap` and the pipeline update `docs/STATUS.md` and `docs/site/`.
- Do not force-push.
- Do not commit secrets.
- Do not weaken acceptance tests after base validation.
