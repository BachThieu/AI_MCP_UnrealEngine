---
name: template-goal
description: End goal — AI_MCP_UnrealEngine is a clean reusable template; user drops Datasmith + CSV in input/, runs steps 1→6, gets a video; render length asked each time (default 0.1 s per day, 30 fps)
metadata:
  type: project
  confirmed: 2026-12-06
---

**Goal (user, 2026-12-06):** this folder becomes a template with no project data and no levels in it, only folders,
scripts, configs and memory. A client puts their Datasmith files in `input/datasmith/` and their CSV in
`input/datatable/`, then runs Step 1 → Step 6 and gets a rendered video. The client does not need to know Unreal.

**Confirmed decisions**
- The template Unreal project already contains our assets (BP_NameLevel, BP_MainCharacter, BP_Actor_Control,
  BP_Main_GameMode, PRESET, S_Date, DT_Data). This folder is copied into that project.
- Nothing project-specific may be hard-coded: level names come from the Datasmith file names, dates from the CSV,
  the camera is placed automatically.
- Camera: one simple automatic camera is enough for now (no orbit / animation yet).
- Render length: **ask the client before every render**, with a suggestion. Default rule: **0.1 s per day** of the
  schedule (StartDay → EndDay; 10 days = 1 s), **30 fps** → 3 frames per day.
- Step 5 (vegetation) is skipped for now and done later.

**Open:** output format (MP4 assumed, not yet confirmed); step 3 script written 2026-12-06, not yet tested in UE; step 5 script missing; step 6 not yet marked verified; no single run-all runner yet (scripts/run_pipeline.py is a 1-line stub).

**Why:** the user wants to hand this to clients who only supply input files and get a 4D construction video.
**How to apply:** when changing any script or config, keep it generic (works for any input set); keep the template
folders empty with .gitkeep. Related: [[workflow-rules]], [[step3-startday-endday]], [[step6-sequence-render]],
[[step5-vegetation]].
