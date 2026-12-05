# Changelog

- 2026-12-05 T039: Ticket edits made on GitHub reach the pipeline before it reads a ticket: session start pulls every open ticket, /ticket and /build pull the ticket they work on, and gate.py pulls its ticket before checking it.
- 2026-12-05 T042: `ghproject.py --pull` never lets a GitHub edit change the ticket's `status:` or its `## Base validation` TEST SHA/TESTS pairs, whatever the edit's shape.
- 2026-12-05 T041: `ghproject.py --pull` never glues a `## ` heading onto the previous line when a merged section lacks a final newline.
- 2026-12-05 T038: `ghproject.py [root] --pull [T<nnn>]` brings ticket edits made on GitHub back into docs/tickets/*.md, merged per section, with `status:` and Base validation TEST SHA/TESTS pairs refused from GitHub.
- 2026-12-05 T037: `ghproject.py` sync pushes each ticket file's full text as its issue body, wrapped in fixed markers so T038 can pull it back byte-exact.
- 2026-12-05 T030: /ticket no longer asks the user to approve assumptions or tests; Claude ticks its own assumptions, and once base validation shows every scenario failing on base, the ticket goes `ready` and /build starts with no question.
- 2026-12-05 T014: `tools/ledger.py --window N` accepts only a positive integer, in both `--window N` and `--window=N` form.
- 2026-12-05 T013: A `## ` line inside a fenced code block is text, not a heading: Verify-round rotation, section parsing and section appends no longer cut or misread fences.
- 2026-12-05 T012: An acceptance test whose path contains spaces is locked like any other: a backtick-quoted span on a `TESTS:` line is one path, and the ready gate refuses a `TESTS:` path missing at its TEST SHA.
- 2026-12-05 T022: Restoring a locked acceptance test never changes any other file: a hard link at the test path gets a fresh file holding the baseline, and the linked file is untouched.
- 2026-12-05 T011: Restoring a locked acceptance test never writes outside it: a symlink at the test path is replaced by a regular file, and a test whose directory resolves outside the repo is reported, not written.
- 2026-12-05 T008: A trailing `# comment` is stripped even when the value holds an apostrophe or other mid-word quote (`it's`, `[don't]`); absorbs T009.
- 2026-12-05 T006: `/retro` shows, per control, how often it fired across the last N done tickets, and lists controls that never fired in that window as removal candidates (decision 0001 D4).
- 2026-12-05 T005: A ticket holds only its latest `## Verify` round; earlier rounds move automatically to `docs/logs/T<nnn>.md` (decision 0001 D5).
- 2026-12-04 T004: After every Bash call, a PostToolUse hook checks each locked acceptance test against its own TEST SHA (decision 0001 D2).
- 2026-12-04 T002: guard_diff checks each acceptance test against the TEST SHA it was committed under, so tests added in a ticket revision get their own baseline.
- 2026-12-04 T010: The done gate (`tools/gate.py`) reads every `RESULT` line in the latest `## Verify`, wherever it sits in the section.
- 2026-12-04 T007: Frontmatter values ignore a trailing `# comment`, as the shipped templates write them.
