# Adapter: Codex CLI

How Codex dispatches one pipeline phase. Read this together with `AGENTS.md`,
which owns the phase order.

## Dispatch

**Codex has no subagents.** Each phase runs as its own `codex exec` subprocess,
which is what makes per-agent model selection possible here at all.

```bash
codex exec -m <the agent's model.codex> --sandbox workspace-write "<phase prompt>"
```

Run them one at a time, in the order `AGENTS.md` specifies, and check the phase's
output file exists before starting the next.

`--sandbox workspace-write` is required: the default sandbox is read-only, so the
Bug Fixer and Unit Test Generator could not write. Prefer it over the deprecated
`--full-auto`.

## Recursion guard

Each child re-reads `AGENTS.md` and would otherwise try to run the whole pipeline
again. The phase prompt already ends with "Execute only this phase; do not
orchestrate the pipeline", and `AGENTS.md` honours it. Keep that sentence in
every prompt you pass.

## Agent to model mapping

| # | Agent | Tier | `-m` value |
|---|---|---|---|
| 1 | `bug-researcher` | balanced | `gpt-5.6-terra` |
| 2 | `research-verifier` | deep-reasoning | `gpt-5.6-sol` |
| 3 | `bug-planner` | balanced | `gpt-5.6-terra` |
| 4 | `bug-fixer` | fast-cheap | `gpt-5.4-mini` |
| 5 | `security-verifier` | deep-reasoning | `gpt-5.6-sol` |
| 6 | `unit-test-generator` | fast-cheap | `gpt-5.4-mini` |

This table is a convenience view. The **authoritative** value is `model.codex` in
that agent's own frontmatter, and AGENTS.md preflight cross-checks the two. If
they disagree, stop rather than guessing which is right.

Why these three: `gpt-5.6-sol` is the detail-and-polish model with the highest
reasoning, `gpt-5.6-terra` is the everyday workhorse, and `gpt-5.4-mini` costs
about 30% of flagship quota at roughly twice the speed and is explicitly
positioned for subagent-style work.

## Quirks

- `gpt-5.4-mini` supports effort up to `high` only; it has no `xhigh`.
- `gpt-5.2` and `gpt-5.3-codex` are deprecated under ChatGPT sign-in. Do not
  reintroduce them.
- Model availability differs between ChatGPT auth and API-key auth. Confirm with
  `/model` in the interactive TUI if a pinned id is rejected.

## Structured output

`codex exec --json` emits newline-delimited events, which is useful if you want a
machine-readable log of the run. Not required by the pipeline.

## If a model id is rejected

Fall back to the tool's default model, continue the run, and record in the run
summary which model actually ran for that phase. Never silently substitute.
