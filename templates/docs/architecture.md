# Architecture
Short, machine-checkable rules. /ticket and /build read this; after compaction the hook re-injects
Layers, Invariants and Don't. Record the reasoning behind a rule in docs/decisions/, not here.

## Layers
Who may import whom, top to bottom. A layer may only import layers below it.
- 

## Invariants
Facts that must stay true everywhere (e.g. "money is integer cents", "all DB access goes through repo/").
- 

## Don't
Things tried and rejected, with the decision record that explains why.
- 

## Boundary check
Optional command that enforces Layers (e.g. `lint-imports`, `npx depcruise src`). Put it in
`.claude/verify-harness.yaml` under `checks.boundaries`.
