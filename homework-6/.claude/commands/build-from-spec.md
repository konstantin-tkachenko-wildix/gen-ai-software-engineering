---
description: Run the full four-agent build chain (spec, code, tests, docs) from a feature brief
argument-hint: <brief-path> [--one-shot]
allowed-tools: Task, Read, Write, Edit, Glob, Grep, Bash
---

Run the four-agent build chain end to end: **brief → specification → source → tests → documentation**.

**Brief:** `$1`
**Mode:** checkpointed by default; `--one-shot` in `$ARGUMENTS` runs straight through without pausing.

Each stage runs as an isolated subagent that reads its inputs from disk. Pass **file paths and role
instructions only** — never inline the brief's content, the spec's content, or any domain fact. If a stage
prompt below would need a domain detail to make sense, that detail is missing from the specification and
belongs there, not here.

Set `RUN_LOG` = `docs/agent-run-log.md` and pass it to every agent. Create the file if absent.

---

## Stage 1 — `spec-writer` → `specification.md`

> Read the brief at `$1`, the specification template (project root `specification-TEMPLATE-hint.md`, else
> `../homework-3/specification-TEMPLATE-example.md`), and `AGENTS.md`. Read any sample data the brief
> references. Write a complete specification to `specification.md` with all five required sections. Every
> Low-Level Task must name both the file and the function to create. Append your entry to `<RUN_LOG>`.

**Gate:** `specification.md` exists; all five sections present; every Low-Level Task block has a concrete
`File to CREATE:` and `Function to CREATE:`; no `TBD` or placeholder text remains.

Match the field labels tolerantly — `^\*{0,2}File to CREATE:` — so a bolded label does not fail an
otherwise-correct spec, and compare the three counts (`Task:`, `File to CREATE:`, `Function to CREATE:`)
against each other rather than against an expected number. A count mismatch means some task is missing a
field, which is the failure that actually matters.

## Stage 2 — `implementer` → source

> Read `specification.md` and `AGENTS.md`. Implement every Low-Level Task in order, creating each file and
> function the spec names. Create the dependency manifest and ignore rules your code implies. Query
> context7 before writing code against any framework and log each query to `research-notes.md`. If the
> specification is silent or ambiguous on any requirement, halt that task and report the gap — do not
> invent it. Append your entry to `<RUN_LOG>`.

**Gate:** every file named in the spec's Ending state exists; the package imports cleanly; the entry point
runs.

**On reported spec gaps:** do not patch the code. Fold the missing requirement into `specification.md`,
then re-run this stage. Record in `<RUN_LOG>` what was added and why. A requirement that lives only in
source is invisible to stages 3 and 4.

## Stage 3 — `test-engineer` → `tests/`

> Read `specification.md` and the implementation source. Derive test cases from the Mid-Level Objectives —
> each becomes at least one test. Add per-module unit tests, an end-to-end integration test, and the test
> configuration wired for coverage. Isolate all filesystem work using temporary directories. Meet the
> coverage bar the specification states and report the figure you actually achieved. Append your entry to
> `<RUN_LOG>`.

**Gate:** the suite passes; measured coverage meets the spec's stated bar.

## Stage 4 — `doc-writer` → documentation

> Read `specification.md`, the implementation source, and the coverage report. Write the README, the run
> instructions, and the presentation source. The README must carry the author name **Konstantin Tkachenko**
> and an ASCII architecture diagram derived from the real component layout. Use real numbers from the
> coverage report. Verify every command you document by running it. Append your entry to `<RUN_LOG>`.

**Gate:** README contains the author name and an ASCII diagram; documented commands were verified.

---

## Driver rules

- **Run the gates yourself** between stages. A gate is a mechanical check, not a judgement — run the
  command, read the file, confirm the condition.
- **A failed gate stops the chain** in both modes. `--one-shot` suppresses the pauses, not the gates.
  Report which gate failed and why; never continue to the next stage on a failure.
- **Checkpointed mode:** after each gate passes, summarise what the stage produced and wait for the user
  before continuing.
- **`--one-shot`:** run all four without pausing, then report the full chain result.
- **Never do a stage's work yourself.** If an agent returns something incomplete, re-run that agent with a
  sharper prompt. Silently finishing its job hides a broken agent definition and breaks the chain for the
  next brief.

## Final report

Per stage: agent name, outputs, gate result. Then the coverage figure, the context7 queries made, every
spec gap found and how it was resolved, and any remaining discrepancy between specification and
implementation.
