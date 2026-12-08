---
name: run-scripts-remote-execution
description: How Claude runs the step scripts inside the open Unreal Editor from cmd — Python Remote Execution (Project Settings), runner ue_run.py; plus 2026-12-04 run decisions (LV_ names, CONTEXT from 4D, skip step 5)
metadata:
  type: project
  confirmed: 2026-12-04
---

**Run method (user chose 2026-12-04):** Claude runs each step script itself from cmd into the open editor via
Python Remote Execution, instead of the user typing `py ...` in the Output Log.
- Setting: **Project Settings → Plugins → Python → Python Remote Execution → Enable Remote Execution?**
  (NOT Editor Preferences — that page only has the user settings; I sent the user there by mistake once).
- Client: `E:\UE_5.8\Engine\Plugins\Experimental\PythonScriptPlugin\Content\Python\remote_execution.py`.
  Wrapper used: discover node → `open_command_connection` → `run_command('"<script>" <args>', unattended=True,
  exec_mode=MODE_EXEC_FILE)` → print output. Was kept in the session scratchpad (not in scripts/); recreate if missing.
- Editor must not be in Play mode (PIE): MCP tools and level loading fail with "The Editor is currently in a play mode".
- Use `PYTHONIOENCODING=utf-8` for the outside-UE checks (the plan prints tree characters).
- In UE 5.8 Python: `World` has no `streaming_levels` property; list sublevels with `EditorLevelUtils.get_levels(world)` +
  `GameplayStatics.get_streaming_level(world, pkg)`.

**Run decisions 2026-12-04 (new full run, steps 1→6):**
- Level names get the `LV_` prefix, upper case, names like 00_MAIN4D (config `level_mapping`): LV_ARCH, LV_EXCA,
  LV_EXISTING, LV_EXISTING_LANDS, LV_EXTDM, LV_LANDSCAPE, LV_SCAFFOLD, LV_SITESETUP, LV_STRUC.
- CONTEXT is NOT imported: use the old level `/Game/4D/LEVEL/CONTEXT` (CONTEXT.udatasmith removed from input).
- Step 5 is skipped for now.
- Reference for the final result: `/Game/4D/LEVEL/00_MAIN4D`.

**Run 2026-12-08 (fresh run after the user deleted the old assets):** the user chose to IMPORT CONTEXT as
`LV_CONTEXT` (added `"CONTEXT.udatasmith": "LV_CONTEXT"` to config `level_mapping`) — this replaces the 2026-12-04
"CONTEXT not imported" decision. Step 1 `--apply` result, read back in Unreal: L_Main + L_Light (5 lights) + 10 LV_
sublevels, all LevelStreamingDynamic; actors ARCH 54, CONTEXT 34, EXCA 9, EXISTING 14, EXISTING_LANDS 153, EXTDM 85,
LANDSCAPE 111, SCAFFOLD 11827, SITESETUP 941, STRUC 93; DT_Data 858 rows; no dirty packages. Test.csv is cp1252, not UTF-8.
Remote exec also accepts `ExecuteStatement` mode for one-line checks.

Step 1 result (verified in Unreal 2026-12-04): L_Main + L_Light + 9 LV_ sublevels, all LevelStreamingDynamic (Blueprint),
DT_Data 858 rows, nothing left dirty. Related: [[workflow-rules]], [[step2-bp-namelevel]].
