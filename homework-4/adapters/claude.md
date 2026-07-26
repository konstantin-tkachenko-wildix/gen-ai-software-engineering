# Adapter: Claude Code

How Claude Code dispatches one pipeline phase. Read this together with
`AGENTS.md`, which owns the phase order.

## Preflight

Check whether `CLAUDE_CODE_SUBAGENT_MODEL` is set in the environment:

```bash
node -e "console.log(process.env.CLAUDE_CODE_SUBAGENT_MODEL ?? '(unset)')"
```

If it is set to anything other than `inherit`, **stop and tell the user to unset
it**. It outranks every other model selection, so it would silently collapse all
six agents onto one model and quietly invalidate the per-agent model design. This
is the one failure mode that produces a plausible-looking run with the wrong
models throughout.

## Dispatch

One `Task` call per phase, sequentially. Wait for each to finish and check its
output file exists before starting the next.

```
Task(
  subagent_type: "general-purpose",
  description:   "<agent name>",
  model:         "<the agent's model.claude>",
  prompt:        "<the standard phase prompt from AGENTS.md>"
)
```

Do **not** create files under `.claude/agents/`. The per-invocation `model`
parameter is what pins the model, so agent definition files would only duplicate
`agents/*.agent.md`.

## Agent to model mapping

| # | Agent | Tier | `--model` / `model:` value |
|---|---|---|---|
| 1 | `bug-researcher` | balanced | `sonnet` |
| 2 | `research-verifier` | deep-reasoning | `opus` |
| 3 | `bug-planner` | balanced | `sonnet` |
| 4 | `bug-fixer` | fast-cheap | `haiku` |
| 5 | `security-verifier` | deep-reasoning | `opus` |
| 6 | `unit-test-generator` | fast-cheap | `haiku` |

This table is a convenience view. The **authoritative** value is `model.claude`
in that agent's own frontmatter, and AGENTS.md preflight cross-checks the two.
If they disagree, stop rather than guessing which is right.

Aliases (`opus`, `sonnet`, `haiku`, `fable`) resolve to the current model in that
family, which is why this project pins aliases rather than dated model ids.

Claude Code resolves a subagent's model in this order, highest first:

1. `CLAUDE_CODE_SUBAGENT_MODEL` environment variable
2. the per-invocation `model` parameter  ← what this pipeline uses
3. the subagent definition's `model` frontmatter
4. the main conversation's model

## Quirks

- Per-invocation model routing needs Claude Code **v2.1.146 or newer**. On older
  versions every mechanism silently falls back to the parent model. Check with
  `claude --version`.
- The main session's own model does not matter — every phase runs in a subagent
  with its model set explicitly.
- Subagents nest at most 5 deep. This pipeline uses one level.

## Fallback

If the `Task` tool is unavailable, run each phase as a subprocess instead:

```bash
claude -p --model <model.claude> --permission-mode acceptEdits "<phase prompt>"
```

## If a model id is rejected

Fall back to the tool's default model, continue the run, and record in the run
summary which model actually ran for that phase. Never silently substitute.
