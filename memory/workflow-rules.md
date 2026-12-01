---
name: workflow-rules
description: How the user wants the pipeline run — step by step, explain understanding first, memory lives in this folder
metadata:
  type: feedback
  confirmed: 2026-12-01
---

- Work **one step at a time**. Don't start the next step until the user says so.
- For any change to Unreal assets: first tell the user what you understood and the exact values you'll set, wait for "go ahead", then do it. After that, check by reading the values back, compile, save, and report.
- **Memory lives in `Unreal_AI_Automation/memory/`**, not in Claude's per-user auto-memory. Read `memory/MEMORY.md` first. When a step's rule is confirmed, write or update a file here and add a line to `memory/MEMORY.md`.

**Why:** This folder is a reusable template for many Unreal projects. Memory saved here goes with the template, so every new project/session starts with the confirmed rules.
**How to apply:** At the start of every session, read memory/MEMORY.md plus the linked step files, then workflows/construction_pipeline.md. Related: [[step2-bp-namelevel]], [[step3-startday-endday]].
