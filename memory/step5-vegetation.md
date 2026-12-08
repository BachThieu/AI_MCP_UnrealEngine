---
name: step5-vegetation
description: Step 5 (trees) rule confirmed 2026-12-08 — every "TREE" group: existing (EXIS) → Hornbeam foliage, others → BP_Eurobeachtree at old positions under the group; replaces the old aerial-photo method
metadata:
  type: project
  confirmed: 2026-12-08
---

**Rule (user, 2026-12-08) — replaces the 2026-12-02 "place trees where the aerial photo shows canopy" test.**
The Datasmith imports contain low-poly SketchUp trees (Deciduous_Tree_028__Elm, Evergreen_Tree_001__Lemon-Scented_Gum,
Deciduous_Tree_139__London_Plane) as StaticMeshActor children of group actors. Replace them with better trees:
- Every plain `Actor` whose label matches `(^|_)TREE(_|$)` is a tree group (TREE, TREE_2, TREE_DEMO_1, TREE_DEMO_EX,
  TREE_PROPOSED, TREE_CONTEXT, TREE_EXIS).
- **Existing** (label contains `EXIS`, i.e. TREE_EXIS): one foliage instance of
  `/Game/EuropeanHornbeam/Geometry/SimpleWind/SM_EuropeanHornbeam_Field_01_FoliageType` per old tree, in the same
  level, then delete the old tree actors. Keep the group actor.
- **All other tree groups** (demolition TREE_DEMO_*, proposed, context, TREE/TREE_2): delete the old children and place
  `/Game/4D/BP_Eurobeachtree` at each old position, attached under the same group (so it follows the 4D parent).
- Values agreed: BP trees uniform scale 0.44, yaw 0; foliage random yaw + scale 0.9–1.1 (seeded). Group actors kept.
- The user will later give exact per-group rules; for now the simple rule above.
- The user mistakenly said "LV_CONTEXT" at first: the groups live in different levels (TREE_EXIS in
  LV_EXISTING_LANDS, TREE_DEMO_* in LV_EXTDM under 18375_DEMO_EXTERNAL_AREAS, TREE/TREE_2/TREE_PROPOSED in LV_LANDSCAPE
  under the SOFTSCAPE BP_Actor_Controls, TREE_CONTEXT in LV_CONTEXT).

**Script:** `scripts/step_05_setup_vegetation.py` + `config/vegetation_mapping.json` (written 2026-12-08 with the user's
permission; dry-run default, `--apply`, `--only <group label>`). Foliage via
`unreal.InstancedFoliageActor.add_instances(world, foliage_type, transforms)` with each sublevel opened as the editor
world; the script checks the instance count in that level rose by exactly N before deleting old trees.
**Applied 2026-12-08** (test `--only TREE_DEMO_EX`, user approved the look at scale 0.44, then all): 304 old trees →
147 Hornbeam foliage instances in LV_EXISTING_LANDS (pitch/roll 0, scale 0.90–1.10) + 157 BP_Eurobeachtree (TREE 22,
TREE_2 18, TREE_CONTEXT 27, TREE_DEMO_1 22, TREE_DEMO_EX 44, TREE_PROPOSED 24; scale 0.44, rot 0, parents kept).
Verified in Unreal: no low-poly tree actor left anywhere, nothing dirty. Screenshot `output/step5_preview/step5_all_groups.png`.
Registry: marked `verified` 2026-12-08 on the user's approval.

**Gotchas found:**
- `unreal.Rotator(a, b, c)` is (roll, pitch, yaw)! Always use keywords `Rotator(roll=, pitch=, yaw=)`. Step 1's Sun was
  created with this mistake (pitch −30, roll −45); fixed 2026-12-08 with the user's OK: step_01 line uses keywords, and
  the Sun in L_Light set to pitch −45, yaw −30, roll 0 and saved.
- After add_instances the InstancedFoliageActor came back "temporarily hidden in editor" (eye icon); viewport-only,
  not saved, no effect on renders. Unhide with `set_is_temporarily_hidden_in_editor(False)` before screenshots.
- Screenshot for the user: set viewport camera + `AutomationLibrary.take_high_res_screenshot` (file appears a moment later).

**Old test (2026-12-02, superseded):** 53 BP_Eurobeachtree placed by aerial-photo canopy in `/Game/4D/LEVEL/00_MAIN4D`
(never saved); files `output/step5_tree_proposal_00_MAIN4D.json`, `output/step5_preview/`.

**How to apply:** per [[workflow-rules]], re-check levels, dry-run, show the plan, wait for approval, apply, then verify
in Unreal (old tree count 0 in each group, BP count/parent/scale, foliage instance count per level). Follows
[[step4-bp-actor-control]].
