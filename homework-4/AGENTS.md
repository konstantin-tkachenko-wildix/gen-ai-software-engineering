# HW4 Agent Pipeline

This file is the orchestrator for a six-agent bug-fixing pipeline. It owns
**when** things run. It deliberately contains no agent instructions and no
tool-specific commands.

- **Who** each agent is, and which model it runs on: `agents/<name>.agent.md`
- **How** your CLI dispatches a phase: `adapters/<tool>.md`
- **When**: this file

---

## Rule 1 — Only one prompt orchestrates

Run the pipeline **only** when the user's prompt is `Execute HW4 pipeline` or an
unambiguous variant of it.

If the prompt instead names a single agent — for example "You are the bug-fixer
agent…" — then execute **only that one agent** and stop. Do not read past this
section, and do not start the pipeline.

This matters because most tools dispatch phases as subprocesses that re-read this
file. Without this rule the pipeline would fork itself at every phase.

## Rule 2 — Identify your adapter

Work out which CLI you are from what you can observe, then read the matching
adapter file and follow it for every dispatch in this run.

| You are | Recognise yourself by | Read |
|---|---|---|
| Claude Code | a `Task` tool that accepts a `model` parameter; reads `CLAUDE.md` | `adapters/claude.md` |
| Codex CLI | running under `codex exec`; a `--sandbox` setting; no subagent tool | `adapters/codex.md` |
| OpenCode | a `task` tool; reads `opencode.json`; models named `provider/model` | `adapters/opencode.md` |
| Cursor CLI | you are `cursor-agent` | `adapters/cursor.md` |

If none of these matches unambiguously, **stop and ask the user** which adapter
to use. Guessing wrong means every phase runs on the wrong model.

## Rule 3 — Preflight

From the `homework-4/` directory:

1. `git status --short src tests` — the working tree **must be clean** for `src/`
   and `tests/`. If a previous run left fixes applied, stop and tell the user to
   revert; research done against an already-fixed tree is meaningless.
2. `npm install` if `node_modules/` is absent.
3. `npm test` and record the result as the baseline. It should be green; if it is
   already red, stop and report — the pipeline cannot distinguish its own
   breakage from pre-existing breakage.
4. `git rev-parse --short HEAD` and record it. Agents cite it in their reports.
5. **Cross-check the model mapping.** For each of the six agents, compare the
   model in your adapter's "Agent to model mapping" table against `model.<tool>`
   in that agent's own frontmatter. The frontmatter is authoritative. If any pair
   disagrees, stop and report the mismatch — do not guess which is correct.

---

## The pipeline

```
bug-researcher → research-verifier → bug-planner → bug-fixer → security-verifier
                                                            → unit-test-generator
```

`BUG_ID` for this run is `001-bill-splitting-errors`.

Dispatch each phase with this prompt, substituting `<name>`, `<tier>` and
`<model>`, and using the mechanism your adapter describes:

> You are the `<name>` agent for HW4, dispatched on model `<model>` (tier
> `<tier>`).
>
> Your first action, before reading anything else, is to append exactly one row to
> `docs/agent-invocations.md`:
> `| <phase number> | <name> | <tier> | <model> | <tool> | <timestamp> |`
>
> Get `<timestamp>` by running `node -e "console.log(new Date().toISOString())"`.
> Do not write a timestamp you did not read from that command.
>
> Then read `agents/<name>.agent.md` and execute it exactly, for
> `BUG_ID=001-bill-splitting-errors`. Read and obey every file listed in its
> `skills:` frontmatter before you start. Work from the `homework-4/` directory.
>
> Execute only this phase; do not orchestrate the pipeline.

Create `docs/agent-invocations.md` during preflight with this header:

```markdown
# Agent Invocation Log

| # | Agent | Tier | Model | Tool | Started |
|---|---|---|---|---|---|
```

Every agent logs its own start this way, on every tool, so the log is a single
record of which agent ran on which model in what order. Six rows in ascending
order is what a complete run looks like; a gap means a phase never started.

An agent has no reliable sense of wall-clock time, which is why the timestamp has
to come out of a command. Timestamps that drift or run backwards mean an agent
guessed, so treat that as a bug in the run, not a rounding error.

| # | Agent | Reads | Writes | Gate |
|---|---|---|---|---|
| 1 | `bug-researcher` | `bug-context.md`, `src/` | `research/codebase-research.md` | output file exists and is non-empty |
| 2 | `research-verifier` | `research/codebase-research.md` | `research/verified-research.md` | **`Result: PASS`**, else stop |
| 3 | `bug-planner` | `research/verified-research.md` | `implementation-plan.md` | at least one change specified |
| 4 | `bug-fixer` | `implementation-plan.md` | `src/`, `fix-summary.md` | **`Overall Status: COMPLETE`** and `npm test` green, else stop |
| 5 | `security-verifier` | `fix-summary.md`, changed files | `security-report.md` | output file exists |
| 6 | `unit-test-generator` | `fix-summary.md`, changed files | `tests/`, `test-report.md` | `npm test` green |

All paths in the Reads and Writes columns are relative to
`context/bugs/001-bill-splitting-errors/` unless they name `src/` or `tests/`.

### Rules for the orchestrator

- Run phases **in order**, one at a time. Phases 5 and 6 both depend only on
  phase 4, so they may run in parallel if your tool supports it; sequential is
  fine and easier to read in a transcript.
- After each phase, confirm the output file exists before starting the next. A
  phase that produced no artifact has failed, whatever it reported.
- Respect the gates. When a gate fails, **stop the pipeline** and report which
  phase failed and why. Do not continue on degraded input, and do not attempt the
  failed agent's work yourself.
- Never do a phase's work in the orchestrator session. Every phase runs through
  the dispatch mechanism so it gets its own model and its own clean context.

### Agent boundaries

These are enforced in each agent file; the orchestrator should also refuse work
that violates them.

- `bug-fixer` is the **only** agent that writes to `src/`.
- `unit-test-generator` is the **only** agent that writes to `tests/`.
- `security-verifier` writes **no code at all** — it produces a report only.
- Researcher, verifier, and planner write documents only.

---

## Finishing

When all six phases are done, write `docs/pipeline-run.md` containing:

- the date, the tool used, and the baseline commit
- a row per phase: agent, model, output file, gate result — taken from
  `docs/agent-invocations.md` and the artifacts on disk
- the final `npm test` summary
- anything that fell back to a default model, and why

Then report to the user: quality level from phase 2, number of changes from
phase 4, findings by severity from phase 5, and the test count from phase 6.
