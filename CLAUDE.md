# Unreal AI Automation — Claude instructions

## Read first (every session)
1. `memory/MEMORY.md`: the memory index. Then open the step files it lists that are relevant.
2. `AGENTS.md`: the general rules for this template (shared with Codex and other agents).
3. `config/project_config.json` and `workflows/construction_pipeline.md`.

@memory/MEMORY.md
@AGENTS.md

## Memory
- The project memory is stored in `memory/` in this folder (it travels with the template). Use it
  **instead of** Claude's per-user auto-memory for anything about this pipeline.
- When the user confirms a rule or procedure for a step, save it as `memory/<slug>.md` (frontmatter:
  name, description, metadata.type) and add a single line to `memory/MEMORY.md`. Update existing files instead of
  making duplicates.

## Working style
- One step at a time; don't start the next step until the user says so.
- Before changing Unreal assets, state your understanding and the exact values, then wait for approval.
- After a change: read the values back, compile, save, and report actual results from Unreal Editor.
