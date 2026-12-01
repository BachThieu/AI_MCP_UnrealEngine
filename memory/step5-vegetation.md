---
name: step5-vegetation
description: Step 5 (trees) history 2026-12-02 — rule "place trees where the image shows tree canopy", test in reference level 00_MAIN4D, 53 canopy trees placed (unsaved), open decisions for next session
metadata:
  type: project
  confirmed: 2026-12-02
---

Step 5 = plant trees by class (existing / demo / propose) in the new project. Not implemented as a script yet (`scripts/step_05_setup_vegetation.py` is still a placeholder, registry `not_implemented`). Today was exploration/test only. Continue tomorrow.

**User's rule (their words, simplified):** look at the image; where the image shows trees/canopy, place trees there. The user looked at my first attempt (copying old tree areas) and said "a lot of area don't have tree" -> trees must cover the vegetated areas of the image, not just where the old trees stood. Chosen: **photo canopy only (53 trees)**, NOT the lawn zones (the 111 lawn proposals were declined). Blueprint to use: `/Game/4D/BP_Eurobeachtree.BP_Eurobeachtree`.

**Reference level:** `/Game/4D/LEVEL/00_MAIN4D` (sublevels CONTEXT, SITESETUP, EXTDM). The ground has the aerial photo on it. It had 59 `BP_Eurobeachtree` actors (z 0 or -4.97, rotation 0, scale 0.44), all in sublevel EXTDM, as children of group actors `Actor_3.TREE_DEMO_1` (16 trees, car-park area x>12000) and `Actor_5.TREE_DEMO_EX` (43 trees). Also 2 InstancedFoliageActors (not inspectable via MCP). This level had its own unsaved changes before I touched it (not mine); I never saved it.

**What was done (all in the open, UNSAVED 00_MAIN4D):**
- Placed 53 new `BP_Eurobeachtree` actors (`CanopyTree_1..53`, outliner folder `NewTrees`, z 0, rot 0, scale 0.44) via MCP at positions of photo-canopy areas. Read-back matched. They are in the PERSISTENT level 00_MAIN4D, not in EXTDM, and not under the TREE_DEMO groups.
- The old 59 trees were NOT deleted (user had earlier said "delete old tree"; then switched to "canopy only, just place"; ask tomorrow). Backup of the old trees: `output/step5_test_00_MAIN4D_old_trees_backup.json`.
- If the editor is closed without saving, the 53 trees are lost; the proposal file can recreate them.
- Files: `output/step5_tree_proposal_00_MAIN4D.json` (164 proposed: 111 lawn + 53 photo_canopy, min spacing 700 cm), previews `output/step5_preview/proposal_*.png` and `result_*.png`. Scratchpad tools used (png decode + colour classification) were temporary.

**How the areas were found (reusable method):** top-down viewport captures (EditorAppToolset.CaptureViewport, pitch -90, yaw 90 so world X runs right-to-left, +Y up), saved from the base64 result, decoded in plain Python (no Pillow installed; don't install packages without asking). Mapping verified with ScreenCoordsToWorld: at camera z=14500 -> 27.6 cm/px (width 29000 cm); at z=7250 -> 13.8 cm/px. Lawn = light yellow-green pixels (R>=150,G>=140,R-B>=55,G-B>=35); photo canopy = dark green pixels inside polygons I outlined by eye. Quarters used: camera (X 14000|0, Y 2800|-2300, z 7250) covering x -7250..21250, y -5150..5650. The far outer edges were not covered. The new project levels (L_251, BanHoa) have NO aerial photo on the ground, so the same method needs the NEARMAP photo (`1366-251StationStreet-1366NEARMAP-354037.jpg` in the Datasmith assets) or another image for them.

**MCP limits found:** SceneTools.add_to_scene_from_asset spawns into the active level (persistent 00_MAIN4D); MCP cannot make EXTDM the active level. With `parent` set it attaches across levels (unreliable) and the xform is parent-LOCAL (a tree went to the wrong place). So placing into EXTDM under TREE_DEMO_1/TREE_DEMO_EX needs a Python script run in the UE Output Log (set EXTDM current, spawn, attach with KEEP_WORLD), like steps 1/2/4.

**Open decisions for next session:**
1. Delete the old 59 trees (backup exists) or keep them?
2. Move/place the new trees into EXTDM under the groups (needs a script; ask permission to write `step_05_setup_vegetation.py`, dry-run first).
3. Check the canopy areas not yet viewed (top-left wooded corner, right edge of the building area), spacing/density, and whether lawn zones should get trees after all.
4. How this maps to the new project levels and the classes existing / demo / propose (and layers).

**Why:** the user wants an automatic rule "image shows trees -> place trees" for Step 5.
**How to apply:** follows [[step4-bp-actor-control]]. Per [[workflow-rules]]: first re-check the current state of all levels (and whether the 53 CanopyTrees still exist / 00_MAIN4D is still unsaved), tell the user what changed, state the plan and values, wait for approval before changing assets.
