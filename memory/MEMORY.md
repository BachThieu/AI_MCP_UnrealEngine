# Memory index — Unreal_AI_Automation

Read this file FIRST at the start of every session, then open the files below that are relevant.
One line per memory. When you save a new memory, put its file in this folder and add a line here.

- [Template goal](template-goal.md) — END GOAL: clean template, client drops Datasmith + CSV, runs steps 1→6, gets video; render length asked each time (0.1 s/day, 30 fps); step 5 later
- [Workflow rules](workflow-rules.md) — step by step; state understanding + values before changing; memory lives in this folder
- [Step 2 BP_NameLevel rule](step2-bp-namelevel.md) — one BP_NameLevel in main level only; Levels Name = all sublevels incl. lighting; main level GameMode = BP_Main_GameMode
- [Step 3 StartDay/EndDay](step3-startday-endday.md) — DT_Data earliest start −10d / latest finish +10d → BP_MainCharacter StartDay/EndDay; script written 2026-12-06 (CSV check OK), test in UE next
- [Step 4 BP_Actor_Control](step4-bp-actor-control.md) — replace ID-named plain Actors (ID in DT_Data) with BP_Actor_Control in place; skip StaticMeshActors; keep label/tree
- [Step 5 vegetation (history)](step5-vegetation.md) — 2026-12-02 test in 00_MAIN4D: 53 photo-canopy trees placed (unsaved, persistent level), old 59 kept, open decisions + MCP limits + method
- [Step 6 sequence + render](step6-sequence-render.md) — user builds Final_Render + MRQ job; render with PRESET (not PRESET_2K), 00_MAIN4D, Render (Local); 150 JPEG frames in Saved/Render; DLSS + streaming warnings
- [Run scripts via remote execution](run-scripts-remote-execution.md) — Claude runs step scripts from cmd into the open editor (Project Settings > Python > Remote Execution); 2026-12-04 run: LV_ names, CONTEXT from /Game/4D/LEVEL, skip step 5
