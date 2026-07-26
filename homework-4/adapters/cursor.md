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

## Model resolution

Read `model.cursor` from the frontmatter of the agent's own file.

Cursor's CLI model catalogue differs from the IDE's and changes often. List what
your account actually has with:

```bash
cursor-agent --list-models
```

If a pinned id is missing, pick the nearest equivalent in the same tier —
`agents/*.agent.md` records the intended tier next to the id.

## Quirks

- The CLI model list is deliberately narrower than the IDE's. Some cheap models
  available in the IDE are not offered to the CLI at all.
- `--model composer-2.5` is known to route to `composer-2.5-fast` and be billed
  as such.
- The interactive `/model` picker often renders empty because its catalogue fetch
  times out. That is a display bug; `--list-models` and `--model` still work.
- Startup `--model` applies for the whole process; there is no reliable
  mid-session switching. This is fine here, since each phase is its own process.

## If a model id is rejected

Fall back to the tool's default model, continue the run, and record in the run
summary which model actually ran for that phase. Never silently substitute.
