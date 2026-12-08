---
name: step3-startday-endday
description: Step 3 procedure — set BP_MainCharacter StartDay/EndDay from DT_Data earliest start −10 days and latest finish +10 days
metadata:
  node_type: memory
  type: project
  originSessionId: 5b585874-ec01-4aed-bc0b-2e99c47b5cf3
  modified: 2026-12-01T08:41:49.795Z
---

Step 3 of the project setup workflow (follows [[step2-bp-namelevel]]). User confirmed this procedure on 2026-12-01.

**Goal:** BP_MainCharacter (Default Pawn Class of BP_Main_GameMode) has two DateTime variables, `StartDay` and `EndDay`, that must cover the whole construction schedule in the data table, with a 10-day buffer on each side.

**Procedure:**
1. Read the data table `/Game/MainContent/DataTable/DT_Data.DT_Data` (columns include `taskName`, `startDay`, `finishDay`; dates are strings in **D/M/YYYY** format, e.g. `27/02/2027`, `1/2/2029`).
2. Find the **earliest startDay** across all rows, and the **latest finishDay** across all rows (latest finish, not latest start).
   - In the unreal-mcp ProgrammaticToolset sandbox, `datetime.strptime` fails, so parse with regex `(\d{1,2})/(\d{1,2})/(\d{4})` → compare as (year, month, day) tuples.
   - Tool names in call_tool are short (e.g. `list_rows`, `get_rows`), with `toolset_name` given separately. Inside execute_tool_script use the full name `editor_toolset.toolsets.data_table.DataTableTools.get_rows`.
3. Calculate: StartDay = earliest start **− 10 days**; EndDay = latest finish **+ 10 days** (calendar days, watch month/year rollover).
4. Set the defaults on `/Game/MainContent/Blueprint/BP_MainCharacter.BP_MainCharacter` with ObjectTools `set_properties`. DateTime format: `YYYY.MM.DD-HH.MM.SS`, e.g. `{"StartDay":"2027.02.17-00.00.00","EndDay":"2029.02.11-00.00.00"}`.
5. Run BlueprintTools `compile_blueprint`, check the values with `get_properties`, then AssetTools `save_assets` with `["/Game/MainContent/Blueprint/BP_MainCharacter"]`.
6. Change only those two variables. Don't touch the data table, the game mode or other variables.

**Result for project CA2526_151026_14H (2026-12-01):** 858 rows; earliest start 27/02/2027 (row 19514 MATERIALS HANDLING), latest finish 1/2/2029 (rows 19543/19545/19546 Council activities) → StartDay 2027.02.17, EndDay 2029.02.11.

**Why:** The timeline needs some space before the first task and after the last one.
**How to apply:** When the user says "step 3" (on this or a new project with a different DT_Data), redo the steps above with fresh data. Before making the change, tell the user the values you found and calculated.

**Tested in Unreal 2026-12-08 (via remote execution):** first in-editor dry-run failed — DT_Data columns of the
user-defined struct S_Date have internal names (`StartDay_9_<32 hex>`). With user approval `_find_column` now also
matches after stripping `_<n>_<32 hex>`. Test.csv had been edited (row 19514 start 10/2/2027) → applied StartDay
2027.01.31, EndDay 2029.02.11 (742 days → suggested 74.2 s / 2226 frames). Read back from the CDO OK, BP up to date,
saved, nothing dirty. DateTime read via MathLibrary.get_year/... works. Registry: marked `verified` 2026-12-08 on the user's approval.

**Script (written 2026-12-06):**
`scripts/step_03_setup_datatable.py` — same style as steps 1/2/4/6 (dry-run by default, `--apply`, log + output JSON).
Inside UE it reads DT_Data (Step 1 already imports the CSV) with DataTableFunctionLibrary
(`get_data_table_column_as_string`), columns matched without case; sets the CDO of BP_MainCharacter_C
(`unreal.DateTime`), compiles, reads back, saves. Outside UE (`python scripts/step_03_setup_datatable.py`) it checks
the CSV only. Also reports schedule days + suggested video length for Step 6 (0.1 s/day, fps from sequence_config;
optional key `seconds_per_day`). CSV check 2026-12-06 on Test.csv: 858 rows → StartDay 2027.02.17, EndDay 2029.02.11,
725 days → suggest 72.5 s = 2175 frames. **Next (2026-12-07):** dry-run + `--apply` inside the editor via remote
execution, read values back, then ask the user to mark it verified. Untested in UE: DateTime read via
`MathLibrary.get_year/month/day`, CDO values surviving `compile_blueprint`.
