# Adapter: Cursor CLI

How `cursor-agent` dispatches one pipeline phase. Read this together with
`AGENTS.md`, which owns the phase order.

## Dispatch

Run each phase as its own `cursor-agent` subprocess.

```bash
cursor-agent -p --force --model <the agent's model.cursor> "<phase prompt>"
```

Run them one at a time, in the order `AGENTS.md` specifies, and check the phase's
output file exists before starting the next.

## Why subprocesses rather than Cursor subagents

Cursor's subagents are documented not to reliably inherit a requested model —
they fall back to the chat's model or to the fast model regardless of what was
asked for. Since per-agent model selection is the point of this pipeline, that
mechanism is unusable here. Pinning `--model` at process startup is the only
dependable way to control which model runs a phase.

## Recursion guard

Each child re-reads `AGENTS.md` and would otherwise try to run the whole pipeline
again. The phase prompt already ends with "Execute only this phase; do not
orchestrate the pipeline", and `AGENTS.md` honours it. Keep that sentence in
every prompt you pass.

## Agent to model mapping

| # | Agent | Tier | `--model` value |
|---|---|---|---|
| 1 | `bug-researcher` | balanced | `claude-sonnet-5-medium` |
| 2 | `research-verifier` | deep-reasoning | `claude-opus-5-thinking-high` |
| 3 | `bug-planner` | balanced | `claude-sonnet-5-medium` |
| 4 | `bug-fixer` | fast-cheap | `composer-2.5` |
| 5 | `security-verifier` | deep-reasoning | `claude-opus-5-thinking-high` |
| 6 | `unit-test-generator` | fast-cheap | `composer-2.5` |

This table is a convenience view. The **authoritative** value is `model.cursor` in
that agent's own frontmatter, and AGENTS.md preflight cross-checks the two. If
they disagree, stop rather than guessing which is right.

These ids were confirmed against `cursor-agent --list-models` on CLI version
`2026.07.23-e383d2b`. Cursor's CLI catalogue differs from the IDE's and changes
often, so re-check with:

```bash
cursor-agent --list-models
```

If a pinned id is missing, pick the nearest equivalent in the same tier —
`agents/*.agent.md` records the intended tier next to the id.

Cursor also accepts parameterised overrides, which is the cleanest way to tune a
tier without changing model family:

```bash
--model 'claude-opus-5[context=1m,effort=high,fast=false]'
```

## Quirks

- The CLI model list is narrower than the IDE's, and Anthropic ids are spelled
  differently here than in Claude Code: `claude-opus-5-thinking-high`, not
  `opus`. Do not copy ids between adapters.
- `--model composer-2.5` is known to route to `composer-2.5-fast` and be billed
  as such.
- The interactive `/model` picker often renders empty because its catalogue fetch
  times out. That is a display bug; `--list-models` and `--model` still work.
- Startup `--model` applies for the whole process; there is no reliable
  mid-session switching. This is fine here, since each phase is its own process.

## If a model id is rejected

Fall back to the tool's default model, continue the run, and record in the run
summary which model actually ran for that phase. Never silently substitute.
