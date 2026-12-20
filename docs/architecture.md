# Architecture
Short, machine-checkable rules. /ticket and /build read this; after compaction the hook re-injects
Layers, Invariants and Don't. Record the reasoning behind a rule in docs/decisions/, not here.

## Layers
Who may import whom, top to bottom. A layer may only import layers below it.
- skills/*/SKILL.md, agents/*.md: prose; call tools by `${CLAUDE_PLUGIN_ROOT}/bin/wf <verb>`, never inline logic
- hooks/*.py: may import tools/wflib.py only
- bin/wf: launcher; runs tools/<verb>.py as subprocesses, imports nothing from tools/
- tools/*.py: CLI scripts; may import tools/wflib.py, not each other
- tools/wflib.py: facade re-exporting tools/wfcore/*.py (shared parsing: ticket frontmatter, sections, harness, git)
- tools/wfcore/*.py: the parts of wflib, split by responsibility; import stdlib and each other only

```layers
hooks/*.py -> tools/wflib.py
tools/wflib.py -> tools/wfcore/*.py
tools/wfcore/*.py -> tools/wfcore/*.py
tools/*.py -> tools/wflib.py
```

## Invariants
- Python standard library only in hooks/ and tools/; tests use unittest, no third-party deps.
- Tools print one result line per finding in a fixed `WORD <id>: value` / `REASON ...` style and use exit codes; skills parse those lines, not prose.
- Agents get paths and result lines only, never another agent's reasoning.
- Hooks must not fail open on parse errors that would unlock acceptance tests.
- After every Bash call hooks/post_tool.py restores changed or deleted locked acceptance tests from their own TEST SHA (working tree only) and blocks; it never deletes files (except the entry at a locked path itself, replaced by a fresh file; no other path or inode is touched).
- Plugin paths go through `${CLAUDE_PLUGIN_ROOT}`; nothing hardcodes the cache or repo path. Tools are reached only through `${CLAUDE_PLUGIN_ROOT}/bin/wf <verb>`, never by a `tools/` path (hooks may still import tools/wflib.py).
- Trust boundary: trusted input is arguments from our own skills/tools/hooks, files the pipeline writes, and Claude Code hook JSON (handle missing or empty, don't harden against crafted content); untrusted is what the builder can touch around locked acceptance tests and ticket text edited on GitHub.

- Prompts name a capability tier (`tier: deep|standard|fast`), never a model. `.workflow/models.yaml` maps tier -> model per host (a project file overrides it); `wf gen` and `wf host-run` resolve it, and `wf gen` fails on a vendor model name anywhere in prompts/ (0009 D1).

## Don't
- Don't add rules as more prompt text when a hook or tool check can enforce them.
- Don't hand-edit docs/STATUS.md or docs/site/ (owned by /wrap and render_status.py).
- Don't write a model name in prompts/; edit .workflow/models.yaml instead.
- Don't hand-edit agents/*.md or skills/*/SKILL.md; edit prompts/ and run `wf gen --host claude`.

## Boundary check
Optional command that enforces Layers (e.g. `lint-imports`, `npx depcruise src`). Put it in
`.claude/verify-harness.yaml` under `checks.boundaries`.
