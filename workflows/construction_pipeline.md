# Construction pipeline

## Step 01: import_datasmith
Create one level per Datasmith file and import it into the matching level.
Only run when the script has been tested and the config is complete. Write results to logs/.

## Step 02: create_bp_level
Place BP_NameLevel in the main level and declare the list of sublevels for the game to load.
Script: scripts/step_02_create_bp_level.py. Config: config/blueprint_mapping.json (bp_level_*).

Rules (confirmed with the user 2026-11-30):
- Template: /Game/MainContent/Blueprint/WalkingMode/BP_NameLevel, variable `Levels Name` (Name array).
- Place EXACTLY 1 BP_NameLevel, and only in the persistent level of the main level (/Game/Maps/L_Main).
  Sublevels must NOT contain a BP_NameLevel.
- `Levels Name` = short names (no path) of ALL sublevels in the main level, including the lighting
  level (L_Light) and hand-added sublevels (e.g. LV_EXCA).
- Reason: on BeginPlay, BP_MainCharacter takes the first BP_NameLevel and calls Load Stream Level for each
  name in `Levels Name`; any sublevel missing from the list will never be loaded.
- If a BP_NameLevel already exists -> keep its order and only add missing sublevels; if there are unknown names, stop and ask.
- Main level World Settings: GameMode Override = /Game/MainContent/Blueprint/BP_Main_GameMode
  (config: blueprint_mapping.main_game_mode). If None -> assign it; if it is a different GameMode -> stop and ask.

Run in the Unreal Output Log: py "<root>/scripts/step_02_create_bp_level.py" (dry-run); add --apply to execute.
Note when working via MCP: set_properties cannot change both the array size and its elements at once
-> set a 1-element array first, then set the full array.

## Step 03: setup_datatable
Import the CSV into the Data Table with the correct Row Struct; take the earliest valid start date and the latest valid finish date, and update the BP Master.
Only run when the script has been tested and the config is complete. Write results to logs/.

Date rules (confirmed with the user 2026-12-01, details: memory/step3-startday-endday.md):
- Data Table: /Game/MainContent/DataTable/DT_Data; columns `startDay`, `finishDay`, strings in D/M/YYYY format.
- Take the EARLIEST startDay and the LATEST finishDay across all rows.
- BP Master = /Game/MainContent/Blueprint/BP_MainCharacter (Default Pawn of BP_Main_GameMode),
  DateTime variables `StartDay` and `EndDay`.
- StartDay = earliest startDay − 10 days; EndDay = latest finishDay + 10 days.
  DateTime values are written as `YYYY.MM.DD-00.00.00`.
- Report the values found and the values to be set to the user BEFORE changing anything; then compile, read back to verify, and save.
- Only change these 2 variables; do not touch the Data Table / GameMode / other variables.
Note when working via MCP: datetime.strptime does not work in the ProgrammaticToolset sandbox -> parse dates with a regex.

## Step 04: assign_bp_actor
Assign BP Actors according to the confirmed mapping rules.
Only run when the script has been tested and the config is complete. Write results to logs/.

## Step 05: setup_vegetation
Classify Existing, Demo, Propose; create layers if needed and per the config.
Only run when the script has been tested and the config is complete. Write results to logs/.

## Step 06: setup_sequence
Set up the Level Sequence and cameras according to the confirmed config.
Only run when the script has been tested and the config is complete. Write results to logs/.

## Original step list (summary of workflows/Steps.txt)
Input: Datasmith file (exported from SketchUp) + CSV data table file.
- Step 1: create a level for each Datasmith file (e.g. create a "struc" level for the "struc" Datasmith file).
- Step 2: create the BP level name for the corresponding levels.
- Step 3: import the data table, then adjust the BP master dates to the project start and end dates (determined from the data table).
- Step 4: assign BP Actors to objects.
- Step 5: plant trees for each tree category (existing - demo - propose); split into matching layers if needed.
- Step 6: set up the sequence and place cameras.
