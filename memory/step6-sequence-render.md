---
name: step6-sequence-render
description: Step 6 — user builds the Level Sequence (Final_Render) + MRQ job by hand; render with config PRESET (not PRESET_2K), map 00_MAIN4D, Render (Local); output 150 JPEG frames in Saved/Render; known warnings
metadata:
  type: project
  confirmed: 2026-12-03
---

Step 6 of the pipeline (workflow: "setup_sequence" — Level Sequence + cameras, then render). Done 2026-12-03 in project `F:\Unreal Engine\CA2526_151026_14H\CA2526.uproject`, engine UE 5.8 at `E:\UE_5.8` (not in the registry, so launch `E:\UE_5.8\Engine\Binaries\Win64\UnrealEditor.exe "<uproject>"`).

**Rules from the user**
- The user creates the sequence and the Movie Render Queue job by hand; Claude only starts the render and checks it.
- Sequence: `/Game/MainContent/Sequence/Final_Render` (LevelSequence). (`/Game/MainContent/Sequence/Render` also exists — not the one to render.)
- Config: **`/Game/4D/PRESET`** (MoviePipelinePrimaryConfig). **Do not use `/Game/4D/PRESET_2K`.**
- Map: `00_MAIN4D` (`/Game/4D/LEVEL/00_MAIN4D`). Executor: **Render (Local)**, After Render: Do Nothing.

**How the render is started (MCP limits)**
- The unreal-mcp toolsets have no Movie Render Queue command and cannot run editor Python, so they cannot press Render. They can find assets, read the log and capture the editor.
- Working method: bring the "Movie Render Queue" window to the front (Win32 ShowWindow/SetForegroundWindow on the UnrealEditor window titled "Movie Render Queue"), screenshot that window 1:1, then click **Render (Local)** only after checking `WindowFromPoint` is that window. A blind click from the scaled CaptureEditorImage missed once because the Claude app covered Unreal.
- Check progress with LogsToolset.GetLogEntries (category LogMovieRenderPipeline) and by counting files in the output folder.

**Result (verified 2026-12-03)**
- Log: `Movie Pipeline completed. Duration: +00:02:16.713`, 1 job finished.
- 150 frames `Final_Render.0000.jpeg`–`Final_Render.0149.jpeg`, 1920x1080, 30 fps (5 s), in `F:\Unreal Engine\CA2526_151026_14H\Saved\Render\`. Frame 0122 checked visually: road, trees, landscape, water, sky render correctly.
- Output is a JPEG sequence, not a video file.

**Known warnings (did not stop the render)**
- `Null setting found in config: PRESET` — PRESET contains a setting from plugin DLSSMoviePipelineSupport, which is not loaded. Fix only if the user asks: enable the plugin or remove the empty setting.
- Sublevels ARCH, ASSET, CONTEXT, EXCA, EXISTING, EXTDM, LANDSCAPE, SCAFFOLD, SITESETUP, STRUC are Blueprint-streamed; MRQ warns they may not be visible unless the sequence has a Level Visibility track. Check frames for missing objects.
- Unsaved editor changes (e.g. the Step 5 test trees, see [[step5-vegetation]]) are included only if they are in the open level at render time.

**Why:** the user wants the final 4D animation rendered from their own sequence with the PRESET quality settings.
**How to apply:** confirm the queue (job Final_Render, PRESET, 00_MAIN4D) by screenshot, press Render (Local), wait until the frame count stops growing and the log says completed, then report frame count, folder, duration and warnings. Follows [[step5-vegetation]]; general rules in [[workflow-rules]].
