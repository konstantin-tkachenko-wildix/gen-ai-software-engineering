# How to Run

Two independent things live here: the **sample application** (a small TypeScript
CLI) and the **six-agent pipeline** that fixes it. You can run the app and its
tests with nothing but Node. Running the pipeline additionally needs one of the
supported AI CLIs, authenticated.

---

## 1. Prerequisites

| Requirement | Notes |
|---|---|
| Node.js 18+ | `node --version`. Ships with `npm`. |
| An AI CLI *(pipeline only)* | One of `claude`, `cursor-agent`, `codex`, `opencode`, already logged in. |

No API keys, `.env` file or database. The app has zero runtime dependencies; the
pipeline reads its configuration from the markdown files in this folder.

All commands below run from the `homework-4/` directory:

```bash
cd homework-4
npm install
```

---

## 2. Run the application

```bash
# Split a bill three ways with a 10% tip
npx tsx src/index.ts split --total 10.00 --people 3 --tip 10

# Export a receipt (privileged; needs the admin token)
npx tsx src/index.ts export --title lunch --body "hello" --out . --token hw4-admin-2f9c1e77
```

`split` prints the subtotal, discount, tip, total, per-person share, and what the
shares actually sum to — that last line is what makes the rounding bug visible.

Or build first and run the compiled output:

```bash
npm run build
node dist/index.js split --total 10.00 --people 3
```

## 3. Run the tests

```bash
npm test
```

On the **fixed** tree this is 33 tests across 5 suites (Claude run) or 31 across 5
(Cursor run). On the original buggy baseline it is 17 across 4 — and green, because
the baseline suite deliberately does not catch the seeded defects.

---

## 4. Run the pipeline

One command starts all six agents in order, on their assigned models, loading their
skills automatically. There is no manual step between phases.

```bash
npm run ai:pipeline:claude      # Claude Code
npm run ai:pipeline:cursor      # Cursor CLI
npm run ai:pipeline:codex       # Codex CLI
npm run ai:pipeline:opencode    # OpenCode
```

`npm run pipeline` is an alias for the Claude variant. Each script is a one-liner
that hands the CLI the trigger prompt `Execute HW4 pipeline`; everything else is
decided by `AGENTS.md`.

Expect **15–25 minutes**. The phases run sequentially, and phases 2 and 5 use a
deep-reasoning model.

### The tree must be clean first

Preflight refuses to start if `src/` or `tests/` have uncommitted changes, because
researching an already-fixed tree is meaningless. To re-run after a previous
pipeline run:

```bash
git checkout -- src tests
```

and remove the generated artifacts under
`context/bugs/001-bill-splitting-errors/` (everything except `bug-context.md`) plus
`docs/agent-invocations.md` and `docs/pipeline-run.md`.

To compare two tools without disturbing an existing run, use a separate worktree at
the pre-pipeline commit:

```bash
git worktree add ../hw4-second-run <pre-pipeline-commit>
cd ../hw4-second-run/homework-4 && npm install
npm run ai:pipeline:cursor
```

### What a successful run produces

```
context/bugs/001-bill-splitting-errors/
├── research/codebase-research.md     # phase 1
├── research/verified-research.md     # phase 2  — must contain "Result: PASS"
├── implementation-plan.md            # phase 3
├── fix-summary.md                    # phase 4  — must contain "Overall Status: COMPLETE"
├── security-report.md                # phase 5
└── test-report.md                    # phase 6
docs/
├── agent-invocations.md              # one row per agent, written at its start
└── pipeline-run.md                   # final report
src/, tests/                          # modified by phases 4 and 6
```

Plus a summary on stdout: research quality, number of changes, findings by
severity, and the final test count.

### Verifying it really ran as intended

```bash
cat docs/agent-invocations.md
```

Six rows, phases 1 to 6, with ascending timestamps and three distinct models
across the tiers. A missing row means that phase never started. Timestamps that
run backwards mean an agent guessed instead of reading the clock — treat that as a
bug in the run.

Then confirm the outcome yourself rather than trusting the reports:

```bash
npm test
git diff --stat src tests
```

---

## 5. Running a single agent

Useful for debugging a phase without paying for the whole pipeline. Name the agent
in the prompt and the recursion guard in `AGENTS.md` will run only that agent:

```bash
claude -p "You are the bug-researcher agent for HW4, dispatched on model sonnet. Read agents/bug-researcher.agent.md and execute it exactly, for BUG_ID=001-bill-splitting-errors. Execute only this phase; do not orchestrate the pipeline." --model sonnet --permission-mode acceptEdits
```

Phases 3 to 6 need their upstream artifacts to exist, so run them in order.

---

## Troubleshooting

| Symptom | Cause and fix |
|---|---|
| Preflight stops, listing dirty paths in `src/`/`tests/` | A previous run's fixes are still applied. Revert as in section 4. |
| A phase is refused permission to run `npm test` | Claude Code print mode needs an allow-list; `.claude/settings.json` provides one. Other CLIs need their non-interactive write flag, which the npm scripts already pass. |
| `cursor-agent` not found | Not on `PATH`. On Windows it installs to `%LOCALAPPDATA%\cursor-agent`. |
| The pipeline appears to start itself repeatedly | Rule 1 of `AGENTS.md` is not being honoured. Every dispatch prompt must end with "Execute only this phase; do not orchestrate the pipeline." |
| A model id is rejected | Model names change. List what your CLI offers (for example `cursor-agent --list-models`) and update `model.<tool>` in the agent frontmatter *and* the adapter's mapping table — preflight cross-checks the two and stops if they disagree. |
| Pipeline stops at a gate | Working as designed. The report names the phase and the reason; fix the input and re-run rather than continuing on degraded input. |
