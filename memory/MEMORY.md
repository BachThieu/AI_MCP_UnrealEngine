# Memory index — Unreal_AI_Automation

Read this file FIRST at the start of every session, then open the files below that are relevant.
One line per memory. When you save a new memory, put its file in this folder and add a line here.

- [Template goal](template-goal.md) — END GOAL: clean template, client drops Datasmith + CSV, runs steps 1→6, gets video; render length asked each time (0.1 s/day, 30 fps); step 5 later
- [Workflow rules](workflow-rules.md) — step by step; state understanding + values before changing; memory lives in this folder
- [Step 2 BP_NameLevel rule](step2-bp-namelevel.md) — one BP_NameLevel in main level only; Levels Name = all sublevels incl. lighting; main level GameMode = BP_Main_GameMode
- [Step 3 StartDay/EndDay](step3-startday-endday.md) — DT_Data earliest start −10d / latest finish +10d → BP_MainCharacter StartDay/EndDay; script tested in UE 2026-12-08 (column-name fix), applied 2027.01.31 → 2029.02.11
- [Step 4 BP_Actor_Control](step4-bp-actor-control.md) — replace ID-named plain Actors (ID in DT_Data) with BP_Actor_Control in place; skip StaticMeshActors; keep label/tree
- [Step 5 vegetation](step5-vegetation.md) — rule 2026-12-08: TREE groups; EXIS → Hornbeam foliage, others → BP_Eurobeachtree (0.44) under group; applied + verified 2026-12-08 (147 foliage + 157 BP)
- [Step 6 sequence + render](step6-sequence-render.md) — user builds Final_Render + MRQ job; render with PRESET (not PRESET_2K), 00_MAIN4D, Render (Local); 150 JPEG frames in Saved/Render; DLSS + streaming warnings
- [Run scripts via remote execution](run-scripts-remote-execution.md) — Claude runs step scripts from cmd into the open editor (Project Settings > Python > Remote Execution); 2026-12-04 run: LV_ names, skip step 5; 2026-12-08 fresh run: CONTEXT imported as LV_CONTEXT, Step 1 OK
