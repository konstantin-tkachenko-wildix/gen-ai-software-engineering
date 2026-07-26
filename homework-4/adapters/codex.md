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

## Model resolution

Read `model.codex` from the frontmatter of the agent's own file, for example
`agents/security-verifier.agent.md` gives `gpt-5.6-sol`.

| Tier used here | Model | Notes |
|---|---|---|
| deep-reasoning | `gpt-5.6-sol` | detail and polish; highest reasoning |
| balanced | `gpt-5.6-terra` | everyday workhorse |
| fast-cheap | `gpt-5.4-mini` | ~30% of flagship quota, 2x faster, built for subagent-style work |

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
