# Unreal AI Automation

- READ FIRST: memory/MEMORY.md (the memory index) and the per-step rule files in memory/.
  When the user confirms a new rule for a step, save it as a file in memory/ and add one line to memory/MEMORY.md.
- Work one step at a time; before changing an asset, state what you understood and the values you will set, and wait for the user's approval.
- Read config/project_config.json and workflows/construction_pipeline.md before doing anything.
- Prefer tested scripts; do not change logic or create new scripts without permission.
- Only run scripts whose status is verified in scripts/registry.json.
- Do not guess Blueprint property names, Row Structs, actor mappings or cameras. Ask if anything is missing.
- Check the inputs, run the steps in order, write logs, and stop on errors.
- Do not overwrite or delete assets, or save changes outside the agreed scope, without permission.
- Do not report success until there is a result from Unreal Editor.
- Keep the source files and the asset folders that come with Datasmith unchanged.
