---
description: Generate a specification from a feature brief using the spec-writer agent (Agent 1)
argument-hint: <brief-path> [output-path]
allowed-tools: Task, Read, Glob
---

Generate a specification from a brief, following the project's specification template.

**Brief:** `$1`
**Output:** `$2` (default: `specification.md` in the project root)

## Steps

1. Confirm the brief at `$1` exists and read it. If it does not exist, stop and say so — do not invent a
   brief or fall back to a previous one.

2. Locate the specification template. Look for `specification-TEMPLATE-hint.md` in the project root first,
   then `../homework-3/specification-TEMPLATE-example.md`. Report which one you used.

3. Invoke the **`spec-writer`** subagent with a prompt containing only file paths and instructions — never
   inline the brief's content, and never add domain facts of your own. The agent reads its own inputs:

   > Read the brief at `$1`, the specification template at `<template path>`, and `AGENTS.md` in the
   > project root. Read any sample data the brief references. Write a complete specification to
   > `<output path>` with all five required sections. Every Low-Level Task must name both the file to
   > create and the function to create. Append your entry to `docs/agent-run-log.md`.

4. When the agent returns, verify the output before reporting success:
   - the output file exists
   - all five sections are present: High-Level Objective, Mid-Level Objectives, Implementation Notes,
     Context, Low-Level Tasks
   - every Low-Level Task block has a non-placeholder `File to CREATE:` and `Function to CREATE:`
   - no `TBD`, `as appropriate`, or unresolved placeholder text remains

5. Report: the output path, the number of Mid-Level Objectives and Low-Level Tasks, any assumptions the
   agent recorded, and — if a check in step 4 failed — exactly which one, rather than a summary that
   implies success.
