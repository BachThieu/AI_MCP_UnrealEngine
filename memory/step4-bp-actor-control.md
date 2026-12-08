---
name: step4-bp-actor-control
description: Step 4 rules — replace ID-named plain Actors (ID in DT_Data) with BP_Actor_Control in place, keep the outliner tree; skip StaticMeshActors; check all levels first
metadata:
  type: project
  confirmed: 2026-12-01
---

Step 4 of the pipeline, as the user said it (2026-12-01). Script: `scripts/step_04_assign_bp_actor.py` (dry-run default, `--apply`, `--limit N`, `--only "<label>"`).

**Rules from the user**
- Applies to every level created in Step 1 (all in /Game/Maps; sublevels of L_Main except L_Light).
- Candidates: actors whose label looks like `16306_BULK_EARTHWORKS` — an ID, then a name. Replace them with `/Game/MainContent/Blueprint/BP_Actor_Control` (child of Actor_Control).
- Each replaced actor's ID must be a row in `/Game/MainContent/DataTable/DT_Data` (16306 -> row 16306). Purpose: each actor takes its information from the data table.
- Only plain `Actor` objects are replaced. **Every StaticMeshActor is skipped** (even if its label has an ID or a `_2` suffix). IDs not in the table (e.g. `2_L0_FACADE`) are skipped.
- **Replace the actor, do not spawn + delete.** The root tree must stay exactly the same (child of b, b child of c): same parent, same children, same transform, same label, same folder. A replaced actor whose child becomes "child of no one" is a failure.
- Row Name is not set by the script: the Blueprint already does it (Actor_Control.SetValueFromDatatable, from the construction script, uses the actor label text before the first "_"), so the label must be kept.
- **Before running Step 4 (and later steps): check the current state of every level, compare with the Step 1 data (`output/step_01_*.json` + source .udatasmith), and tell the user what changed.** The user edits the levels by hand between steps; never assume the old data. See [[workflow-rules]].

**Technical findings (test 2026-12-01)**
- The MCP toolsets cannot replace actors; the script runs in the UE Output Log (Python). It uses `EditorLevelLibrary.convert_actors`.
- convert_actors loses the old actor's attached children. Fix in the script: detach the children first, replace, then re-attach the same child actors.
- BP_Actor_Control's root is Movable, Datasmith StaticMeshActors are Static; Unreal silently refuses to attach a Static child to a Movable parent. The script sets the child's root to Movable before re-attaching (logged). This is a side effect the user was told about.
- `rerun_construction_scripts` does not exist in this UE Python API (script now calls it only if present); the construction script already runs on creation (Row Name, Category, dates were filled correctly).

**State**
- VERIFIED 2026-12-02 (checked in Unreal via MCP after the user ran the script on all levels): L_251 has 23 BP_Actor_Control actors, BanHoa has 1 (`16306_BULK_EARTHWORKS`, children `Group_3`, `DIRT_EX_2`). Parents and children unchanged, labels kept, Row Name = ID, Category and dates filled from DT_Data, no plain ID actor left, no orphan mesh. Child meshes of replaced actors are Movable. Registry status of step 4 set to `verified`.

**Run 2026-12-08 (fresh project, via remote execution):** levels matched Step 1 exactly before the run. Applied on all:
77 replaced (ARCH 23, STRUC 35, LANDSCAPE 7, EXTDM 6, SCAFFOLD 4, EXCA 1, SITESETUP 1; CONTEXT/EXISTING/EXISTING_LANDS 0),
279 skipped (207 IDs 0/2/3 not in DT_Data, 72 StaticMeshActors), 805 child meshes set Static -> Movable. Verified in
Unreal: 77 BP_Actor_Control_C, Row Name = label ID for all, every one has a parent, child counts = log, no plain ID actor
left, no unparented actor in LV_ levels, nothing dirty. BP_Actor_Control vars readable by Python: `Row Name`, `Category`
(date var names not found under StartDay/FinishDay — not checked).

**Why:** the user wants each actor in the 4D timeline to pull its schedule info from DT_Data by ID without breaking the scene hierarchy.
**How to apply:** check current levels vs Step 1 and report changes, then dry-run, then `--apply`, then verify every replaced actor via MCP (class, label, parent, children, Row Name, dates). Follows [[step3-startday-endday]].
