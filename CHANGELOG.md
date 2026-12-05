# Changelog

- 2026-12-04 T002: guard_diff checks each acceptance test against the TEST SHA it was committed under, so tests added in a ticket revision get their own baseline.
- 2026-12-04 T010: The done gate (`tools/gate.py`) reads every `RESULT` line in the latest `## Verify`, wherever it sits in the section.
- 2026-12-04 T007: Frontmatter values ignore a trailing `# comment`, as the shipped templates write them.
