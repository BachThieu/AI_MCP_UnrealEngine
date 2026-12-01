---
name: step2-bp-namelevel
description: Step 2 rule — one BP_NameLevel in main level only, Levels Name lists all sublevels incl. lighting, main level GameMode = BP_Main_GameMode
metadata:
  type: project
  confirmed: 2026-11-30
---

Step 2 of the Unreal_AI_Automation pipeline (confirmed by user 2026-11-30, applied to /Game/Maps/L_Main):
- Place exactly ONE `/Game/MainContent/Blueprint/WalkingMode/BP_NameLevel` actor, only in the main (persistent) level. Sublevels must never contain one.
- Set its `Levels Name` array to the short names of ALL sublevels of the main level, including the lighting level (L_Light) and hand-added ones (e.g. LV_EXCA).
- Set the main level World Settings GameMode Override to `/Game/MainContent/Blueprint/BP_Main_GameMode` (only if currently None; stop and ask if another GameMode is set).

**Why:** BP_MainCharacter on BeginPlay takes the first BP_NameLevel and calls Load Stream Level for each name; missing names never load.

**How to apply:** Use scripts/step_02_create_bp_level.py (dry-run, then --apply) or MCP. Spec is in workflows/construction_pipeline.md. Next step: [[step3-startday-endday]].
