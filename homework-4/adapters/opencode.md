# Adapter: OpenCode

How OpenCode dispatches one pipeline phase. Read this together with `AGENTS.md`,
which owns the phase order.

## Dispatch

Run each phase as its own `opencode run` subprocess. This pins the model per
phase without needing agent definition files.

```bash
opencode run --auto -m <the agent's model.opencode> "<phase prompt>"
```

Run them one at a time, in the order `AGENTS.md` specifies, and check the phase's
output file exists before starting the next.

`--auto` auto-approves permissions that are not explicitly denied, which
non-interactive runs need.

## Why not the built-in `task` tool

OpenCode does have subagents, invoked through the `task` tool, but they are
defined by markdown files in `.opencode/agents/` and take their model from that
file's frontmatter. Using them would mean duplicating all six agents into a
second location purely to carry a `model:` line. Subprocess dispatch reads
`agents/*.agent.md` directly and keeps one copy.

## Recursion guard

Each child re-reads `AGENTS.md` and would otherwise try to run the whole pipeline
again. The phase prompt already ends with "Execute only this phase; do not
orchestrate the pipeline", and `AGENTS.md` honours it. Keep that sentence in
every prompt you pass.

## Agent to model mapping

OpenCode uses `provider/model` form.

| # | Agent | Tier | `-m` value |
|---|---|---|---|
| 1 | `bug-researcher` | balanced | `anthropic/claude-sonnet-5` |
| 2 | `research-verifier` | deep-reasoning | `anthropic/claude-opus-5` |
| 3 | `bug-planner` | balanced | `anthropic/claude-sonnet-5` |
| 4 | `bug-fixer` | fast-cheap | `anthropic/claude-haiku-4-5` |
| 5 | `security-verifier` | deep-reasoning | `anthropic/claude-opus-5` |
| 6 | `unit-test-generator` | fast-cheap | `anthropic/claude-haiku-4-5` |

This table is a convenience view. The **authoritative** value is `model.opencode`
in that agent's own frontmatter, and AGENTS.md preflight cross-checks the two. If
they disagree, stop rather than guessing which is right.

Because OpenCode is provider-agnostic, these ids depend on which providers you
have configured, and unlike the Claude Code and Cursor adapters they have **not**
been verified against an installed CLI. Confirm before your first run:

```bash
opencode models
```

If you are running with a different provider, substitute the equivalent tier —
`agents/*.agent.md` documents the intended tier alongside the id.

## Quirks

- `--variant` sets provider-specific reasoning effort, if you want the
  deep-reasoning phases to think harder.
- `--format json` gives raw JSON events, useful for logging a run.
- Do not create `.opencode/agents/` files for this pipeline.

## If a model id is rejected

Fall back to the tool's default model, continue the run, and record in the run
summary which model actually ran for that phase. Never silently substitute.
