# 0004 GitHub issue is the ticket record
status: proposed (user, 2026-12-05); accepted by T040

## Context
Tickets live only in docs/tickets/*.md and the board mirrors them one way; edits on GitHub are overwritten (tools/ghproject.py). The user wants to read and edit tickets on GitHub.

## Decision
The ticket's issue holds its full text and is the record. docs/tickets/*.md stays committed as a local copy, pulled from the issue before hooks and gates read it. Pull merges per `##` section against the last-synced copy; when both sides changed the same section, GitHub wins. Two things a GitHub edit can never change: `## Base validation` TEST SHA/TESTS pairs (append-only) and `status:` (owned by the pipeline); such edits are refused, the local value kept and pushed back. Offline, the local copy is used with a warning; the test lock never fails open.

## Consequences
Every pull point needs `gh`; WF_NO_GITHUB=1 keeps the old file-only mode. Split into T037-T040.
