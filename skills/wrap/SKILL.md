---
name: wrap
description: Short session wrap-up before /clear or /compact. Captures state into the ticket, then calls /handoff. Use for /wrap.
disable-model-invocation: true
---
# /wrap
Do in order, tersely:
1. Uncommitted work? Commit at a green point or note why not.
2. Ensure the active ticket's `status:` and any `[CLARIFICATION NEEDED]`/`## Bindings` are current.
3. Invoke /handoff.
