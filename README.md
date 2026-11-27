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
- [Ticket Format](#ticket-format)
- [Status and Handoffs](#status-and-handoffs)
- [Verification](#verification)
- [Hooks and Guards](#hooks-and-guards)
- [Tools](#tools)
- [Repository Structure](#repository-structure)
- [Test the Plugin](#test-the-plugin)
- [Conventions](#conventions)

## Map

Each phase runs in its own session.
`docs/backlog.md` hands work from `/roadmap` to `/ticket`.
After that, the ticket file is the only handoff between sessions.
Hooks run under every session.

```mermaid
flowchart LR
    B["brainstorming<br/><i>Opus</i>"] -->|design doc| R["/roadmap<br/><i>Opus</i><br/>backlog + epics"]
    R -->|writes| BL[("docs/backlog.md<br/>ordered tickets")]
    BL -->|next planned row| T["/ticket<br/><i>Opus</i><br/>draft → ready"]
    T -->|ticket| BU["/build<br/><i>Sonnet, fresh session</i><br/>ready → building → verifying"]
    BU -->|commits| V["/verify<br/><i>Sonnet, fresh session</i><br/>verifying → uat"]
    V -->|verdict| U["/uat<br/><i>Sonnet, with you</i><br/>uat → done"]
    U -->|approved| S["/ship<br/>checks, PR, merge, pull main"]

    T -.->|split adds a row| BL
    T -.spawns.-> EX(["explore · Haiku<br/>finds reuse candidates"])
    T -.spawns.-> BV(["base-validator · Sonnet<br/>commits failing tests"])
    V -.spawns.-> BR(["breaker · Sonnet<br/>edge-case probes"])

    BU -->|"[CLARIFICATION NEEDED]<br/>or [BLOCKED]"| T
    V -->|"[CLARIFICATION NEEDED]"| T
    V -->|fail| BU
    U -->|rejected| BU
    BU -->|same failure after a /ticket fix| ST{{"status: stuck<br/>only you clear it"}}
```

At the end of every session, `/wrap` calls `/handoff`.
`/handoff` runs `tools/render_status.py`, which writes `docs/STATUS.md` and `docs/site/`.
Run `/init-project` one time for each repository.

| Hook | When | What it does |
| --- | --- | --- |
| `hooks/session_start.py` | SessionStart | Loads `docs/STATUS.md`. After compaction, it adds the active ticket constraints and architecture rules again. |
| `hooks/pre_tool.py` | Before a tool call | Locks acceptance tests after `ready`. Protects `stuck` status. Blocks or asks before unsafe actions. Checks new dependencies. |
| `hooks/post_tool.py` | After a tool call | Records `[BLOCKED]` after the third identical failure. Refuses `ready` without approved assumptions and a `TEST SHA`. |
| `hooks/require-handoff.sh` | PreCompact | Blocks a manual compaction if `docs/STATUS.md` is older than 15 minutes. |
| `hooks/bg-handoff.sh` | SessionEnd on `/clear` | Writes a backup handoff note with Haiku. |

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

### Phase 1: Plan the Roadmap

Start with a brainstorming session.
Approve its design doc.
Then run:

```text
/roadmap
```

The command does these actions:

1. Reads the design doc, product, architecture, and decisions.
2. Sizes the vision.
3. Proposes an ordered ticket list.
4. Writes `docs/backlog.md` after your approval.
5. For a large vision, also writes one `docs/epics/E<nn>-<slug>.md` for each journey group.
6. Commits the roadmap.

A small vision has one user journey and about six tickets or fewer.
It gets only `docs/backlog.md`.
A large vision has several independent journeys or more tickets.
It gets epics, and `docs/backlog.md` also indexes them.

Each backlog row has an id, slug, one-line goal, epic, dependencies, line estimate, layers, and status.
The roadmap does not contain scenarios, assumptions, or tests.
`/ticket` writes those.
Run `/roadmap` again to revise the backlog.
It appends new rows and never renumbers existing rows.

### Phase 2: Create a Ticket

Run:

```text
/ticket
```

Without an argument, the command takes the first `planned` backlog row with completed dependencies.
Run `/ticket T003` to choose a row.
The command does these actions:

1. Interviews you for testable outcomes.
2. Finds existing code that can be reused.
3. Writes `docs/tickets/T<nnn>-<slug>.md`.
4. Creates acceptance tests.
5. Runs the tests on the base commit.
6. Commits the acceptance tests.
7. Records the test SHA and test paths.
8. Sets the backlog row to `ticketed`.

If a ticket exceeds its line budget, the command splits it.
It adds the new row to `docs/backlog.md`.

The user must approve every unchecked assumption.
The ticket status changes to `ready` only after approval.
To revise an existing ticket, run:

```text
/ticket T001
```

Use this command to answer `[CLARIFICATION NEEDED]` items.
Use this command to revise a ticket after `[BLOCKED]`.

### Phase 3: Build

Start a fresh Claude Code session.
Run:

```text
/build T001
```

The build phase requires a `ready` ticket.
It also requires the ticket dependencies to be done.
The build phase does these actions:

- Reuses existing helpers.
- Reads only the ticket, architecture, and planned files.
- Locks acceptance tests that belong to the ticket.
- Implements the ticket scenarios.
- Runs narrow tests first.
- Runs the full test suite and lint checks.
- Records uncertain areas under `## Build notes`.
- Changes the ticket status to `verifying`.

If a scenario is unclear, the build stops.
It appends `[CLARIFICATION NEEDED]` to the ticket.
It does not guess at the requirement.
If the same test failure occurs three times, the build stops.
It appends `[BLOCKED]` to the ticket.
It requires `/ticket T001` before a new implementation attempt.

### Phase 4: Verify

Start a fresh Claude Code session.
Run:

```text
/verify T001
```

The verify phase does not reuse the build session's reasoning.
It uses the ticket, acceptance tests, source files, and verification output.
The verify phase does these actions:

1. Compares the diff with the base test commit.
2. Rejects acceptance-test changes.
3. Rejects removed assertions and test skips.
4. Rejects tests that mock the code under test.
5. Runs the ticket scenarios.
6. Runs the full suite, lint, and type checks.
7. Runs configured security and quality checks.
8. Starts the breaker agent.
9. Writes scenario results to the ticket.
10. Renders `docs/STATUS.md` and `docs/site/`.

If verification passes, the ticket status changes to `uat`.
If verification fails, the ticket status changes to `building`.
The build phase can correct the implementation.
If a requirement is wrong, verification adds `[CLARIFICATION NEEDED]`.
The ticket then returns to `/ticket T001`.

### Phase 5: Accept

Start a fresh Claude Code session.
Run:

```text
/uat T001
```

The acceptance phase requires a `uat` ticket.
It creates a risk-ranked review packet.
It shows only relevant diff areas.
The review packet includes:

- Authentication changes
- Input and I/O changes
- Serialization changes
- Cryptographic changes
- Migration changes
- Architecture boundary changes
- Invariant changes
- Off-plan files
- Dependency changes
- Untested logic

The default explain gate asks the user to describe the change in two lines.
Set `explain_gate: false` in `.claude/verify-harness.yaml` to skip this gate.
If the user approves the change:

1. Run the full regression suite.
2. Run lint and type checks.
3. Append `## UAT <date>: approved` to the ticket.
4. Set the ticket status to `done`.

If the user rejects the change:

1. Record concrete reasons.
2. Set the ticket status to `building`.
3. Run `/build T001`.

### Phase 6: Ship

Run:

```text
/ship
```

The command runs the tests and lint checks.
It commits uncommitted work.
It merges the branch into `main` through a pull request.
It pulls `main` back to the local repository.
In a plugin repository, it increases the patch version and updates the installed plugin.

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
- `## Assumptions`
- `## Edge cases`
- `## Files`
- `## Reuse`
- `## Dependencies`
- `## Scenarios`

The `Goal` section defines the observable result.
The `Out of scope` section prevents scope expansion.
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
| `ready` | Assumptions and tests are approved. |
| `building` | Implementation is active. |
| `verifying` | Independent verification is active. |
| `uat` | The user can review and approve the change. |
| `done` | The user accepted the change. |
| `stuck` | The same failure returned after a ticket fix. |

A ticket can set these risk values:

- `auth`
- `input`
- `io`
- `serialization`
- `crypto`
- `migration`

The build and acceptance phases apply extra checks to risk areas.

## Status and Handoffs

The source of workflow state is `docs/STATUS.md`.
The status board is generated from tickets and epics.
Do not edit the board region by hand.
Run:

```text
/handoff
```

The command:

1. Updates the handoff note in `docs/STATUS.md`.
2. Renders the board region.
3. Renders `docs/site/status.html`.
4. Renders one HTML page for each ticket.

Run:

```text
/wrap
```

The command does these actions:

1. Checks for uncommitted work.
2. Updates the active ticket status.
3. Records clarification items.
4. Runs `/handoff`.

Run `/wrap` before compact or clear operations.
The session-start hook restores `docs/STATUS.md` after startup.
After compact, it restores the active ticket constraints and architecture rules.

## Verification

The repository provides three verification tools.

### Diff Guard

Run the diff guard with a ticket:

```bash
python3 tools/guard_diff.py docs/tickets/T001-x.md
```

The diff guard compares the worktree with the ticket's `TEST SHA`.
It fails on these conditions:

- Acceptance test changes
- Removed assertions
- Added skip or only markers
- Deleted test files
- Mocks that target changed code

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

### Verification Harness

Configure project commands in `.claude/verify-harness.yaml`.

```yaml
verbs: {}
fixtures: {}
cleanup: []
checks:
  sast: ""
  boundaries: ""
  dupes: ""
  mutate: ""
explain_gate: true
```

Use `verbs` for named test commands.
Use `fixtures` for test data.
Use `cleanup` for cleanup commands.
Use `checks` for optional changed-file checks.
Use `.claude/verify-harness.local.yaml` for local or secret configuration.
Do not commit local configuration.
The `{files}` value expands to changed source files.
The verify phase passes this value to each configured check.

## Hooks and Guards

The plugin installs hooks for tool calls and session transitions.

### Test Guard

Acceptance tests are read-only in these states:

- `building`
- `verifying`
- `uat`
- `stuck`

The guard denies direct writes to these tests.
It also denies shell commands that modify locked test files.
Use `/ticket T001` when an acceptance test is wrong.
Do not change the test during implementation.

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
After three matching failures, it:

1. Appends `[BLOCKED]` to the ticket.
2. Records a fingerprint.
3. Stops further build actions.

If the same failure returns after `/ticket`, the ticket becomes `stuck`.
Only the user can change `stuck` status.

### Compaction Guard

The plugin blocks a manual compaction if the handoff is older than 15 minutes.
It does not block automatic compaction.
Run `/wrap` before the compact operation.

## Tools

The repository has these main components:

| Path | Purpose |
| --- | --- |
| `skills/` | Slash-command instructions |
| `agents/` | Base validation, adversarial breaker, and read-only explore agents |
| `hooks/` | Tool guards and session hooks |
| `tools/guard_diff.py` | Diff and test-theater guard |
| `tools/render_status.py` | Status board and HTML renderer |
| `tools/wflib.py` | Ticket parser and shared hook functions |
| `templates/` | Project, ticket, backlog, and epic templates |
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
- Use a fresh session for build, verify, and UAT.
- Run `/wrap` before `/clear` or compact.
- Let `/handoff` update `docs/STATUS.md` and `docs/site/`.
- Do not force-push.
- Do not commit secrets.
- Do not weaken acceptance tests after base validation.
