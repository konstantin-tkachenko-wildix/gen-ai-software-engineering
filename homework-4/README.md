# Homework 4: Multi-Agent Bug-Fixing Pipeline

> **Student Name**: Kostiantyn Tkachenko
> **Date Submitted**: 2026-07-26
> **AI Tools Used**: Claude Code (Opus 5, Sonnet 5, Haiku 4.5), Cursor CLI (`cursor-agent`: Claude Opus 5 Thinking, Claude Sonnet 5, Composer 2.5)

## Overview

A six-agent pipeline that takes a bug report written in user language, finds the
cause in a real codebase, fact-checks its own research, plans a fix, applies it,
security-reviews the diff, and writes tests for it — end to end, from a single
command:

```bash
npm run ai:pipeline:claude     # or :cursor, :codex, :opencode
```

Each agent runs in its own subprocess on its own **explicitly chosen model**, so a
frontier model does the adversarial reasoning while a cheap model does the
mechanical transcription. Nothing about the pipeline is tied to one vendor: the
same six agent definitions run on Claude Code, Cursor CLI, Codex CLI or OpenCode,
and only a small per-tool adapter file changes.

The pipeline operates on `receipt-split`, a small TypeScript CLI in `src/` that
splits a restaurant bill. It ships with four seeded defects — two logic bugs and
two security holes — so the pipeline has genuine work to do and the before/after
state is verifiable.

## The pipeline

```mermaid
flowchart LR
  A["1. Bug Researcher<br/>balanced"] --> B["2. Research Verifier<br/>deep-reasoning"]
  B --> C["3. Bug Planner<br/>balanced"]
  C --> D["4. Bug Fixer<br/>fast-cheap"]
  D --> E["5. Security Verifier<br/>deep-reasoning"]
  D --> F["6. Unit Test Generator<br/>fast-cheap"]
```

Each arrow is also a **gate**. Phase 2 must write `Result: PASS`, phase 4 must
write `Overall Status: COMPLETE` with a green suite, phase 6 must leave the suite
green. A failed gate stops the pipeline instead of letting a later agent build on
research that was never confirmed.

| # | Agent | Reads | Writes | Gate |
|---|---|---|---|---|
| 1 | `bug-researcher` | `bug-context.md`, `src/` | `research/codebase-research.md` | artifact exists |
| 2 | `research-verifier` | phase 1 output, `src/` | `research/verified-research.md` | `Result: PASS` |
| 3 | `bug-planner` | phase 2 output | `implementation-plan.md` | ≥ 1 change specified |
| 4 | `bug-fixer` | phase 3 output | `src/`, `fix-summary.md` | `COMPLETE` + tests green |
| 5 | `security-verifier` | phase 4 output, changed files | `security-report.md` | artifact exists |
| 6 | `unit-test-generator` | phase 4 output, changed files | `tests/`, `test-report.md` | tests green |

Write permissions are exclusive by design: only the fixer touches `src/`, only the
test generator touches `tests/`, and the security verifier writes no code at all.

## Model selection

Three tiers, assigned by what the phase actually demands. Full reasoning lives in
each agent's `model_rationale` frontmatter; the short version:

| # | Agent | Tier | Why this tier |
|---|---|---|---|
| 1 | `bug-researcher` | balanced | Wide, shallow reading to locate suspect code. Competent comprehension, no consequential decision, and its output is fact-checked downstream. |
| 2 | `research-verifier` | **deep-reasoning** | The pipeline's only defence against hallucinated research. Catching a reference two lines off, or a snippet reworded into a different meaning, needs care and the willingness to fail a document that reads convincingly. A cheap model rubber-stamps plausible prose, which makes the gate worthless. |
| 3 | `bug-planner` | balanced | Real design judgement, but over four small modules from an already-verified brief. |
| 4 | `bug-fixer` | **fast-cheap** | Every decision was made upstream; the plan contains literal before/after blocks. A cheap model is also less likely to wander off-plan and "improve" things nobody asked for. |
| 5 | `security-verifier` | **deep-reasoning** | Adversarial reasoning about what an attacker can reach, and it has to notice what is *absent*. A missed critical finding is the most expensive failure the pipeline can produce. |
| 6 | `unit-test-generator` | **fast-cheap** | Scaffolding against a fixed rubric, with correctness checked by running the suite rather than by trusting the model. |

Concrete model ids per tool, resolved from each agent's `model.<tool>` frontmatter:

| Tier | Claude Code | Cursor CLI | Codex CLI | OpenCode |
|---|---|---|---|---|
| deep-reasoning | `opus` | `claude-opus-5-thinking-high` | `gpt-5.6-sol` | `anthropic/claude-opus-5` |
| balanced | `sonnet` | `claude-sonnet-5-medium` | `gpt-5.6-terra` | `anthropic/claude-sonnet-5` |
| fast-cheap | `haiku` | `composer-2.5` | `gpt-5.4-mini` | `anthropic/claude-haiku-4-5` |

## How it is put together

```
AGENTS.md                    # orchestrator: WHEN things run. No agent text, no tool commands.
CLAUDE.md                    # one line, points at AGENTS.md
agents/*.agent.md            # WHO each agent is + WHICH model, one file per agent
adapters/{claude,cursor,codex,opencode}.md   # HOW this CLI dispatches a phase
skills/                      # rubrics the agents must obey
context/bugs/001-.../        # the bug report and every artifact the run produces
docs/                        # invocation log, run reports, cross-tool evidence
src/, tests/                 # the sample application
```

Three deliberate decisions shaped this:

**One definition per agent, never duplicated per tool.** The obvious approach —
copy the agents into `.claude/agents/`, `.cursor/agents/`, and so on — means six
files drifting in four places. Instead the six `agents/*.agent.md` files are the
only source of truth, and each tool reaches them through a thin adapter that
describes only what is genuinely tool-specific: the dispatch mechanism, how a
model id is passed, and known quirks.

**No environment variables.** An earlier design passed `HW4_TOOL` and
`HW4_MODEL_<AGENT>` through `cross-env`. That put the same information in two
places and added a dependency to express something the orchestrator can already
read from a file. Everything now lives in markdown: `AGENTS.md` decides when,
`agents/*.agent.md` decides which model, `adapters/*.md` decides how.

**A recursion guard.** Most CLIs dispatch a phase as a subprocess, and that
subprocess re-reads `AGENTS.md`. Without a guard, phase 1 would start its own
six-phase pipeline, which would each start six more. Rule 1 of `AGENTS.md` says
that the pipeline runs only for the prompt `Execute HW4 pipeline`; a prompt that
names a single agent runs that agent and stops.

## The sample application

`receipt-split` is a dependency-free TypeScript CLI:

```bash
npx tsx src/index.ts split --total 10.00 --people 3 --tip 10
npx tsx src/index.ts export --title lunch --body "hello" --out . --token <token>
```

Seeded defects, described in `context/bugs/001-bill-splitting-errors/bug-context.md`
as **symptoms only** — no file names, no line numbers, the way a QA report arrives:

| Kind | Defect | Where |
|---|---|---|
| Bug | Even split uses `Math.round` per share, so shares do not sum back to the total | `src/split.ts` |
| Bug | Discount percentage is unbounded, so a 150% discount produces a negative total | `src/discount.ts` |
| Security | Receipt export shells out through `execSync` with unescaped input — command injection | `src/export.ts` |
| Security | Hardcoded admin token compared with `===`, so it is timing-unsafe | `src/auth.ts` |

The first three appear in the report as user-facing symptoms. The fourth is not
mentioned at all — it is there for the security verifier to find on its own, which
both runs did.

The baseline suite (17 tests) passes **with the bugs present**, which is the point:
a suite that already caught them would leave the pipeline nothing to find.

## Results

The pipeline was run end to end on two different tools, each from the clean buggy
baseline. The cursor run used an isolated `git worktree` so it could not see the
Claude run's output.

| | Claude Code | Cursor CLI |
|---|---|---|
| Wall clock | ~16 min | ~21 min |
| Research quality (phase 2) | B (Sound) — PASS | B (Sound) — PASS |
| Changes applied (phase 4) | 5 across 4 files | 3 across 3 files |
| Security findings (phase 5) | 1 HIGH, 2 MEDIUM, 3 LOW, 1 INFO | 1 HIGH, 1 MEDIUM, 3 LOW, 1 INFO |
| Tests | 17 → **33** green | 17 → **31** green |
| Model fallbacks | none | none |

Both runs fixed all three reported symptoms, and both independently flagged the
unreported hardcoded token in `src/auth.ts` as HIGH — including the fact that phase
4 never touched it, since it was outside the plan's scope.

The two tools disagreed in an instructive way. On the unbounded discount, Claude's
fixer **threw a `RangeError`** and added CLI handling to exit 1; Cursor's fixer
**clamped** the percentage into `[0, 100]`. Both satisfy the bug report, and
neither is wrong — the plan left the policy open, which the phase-2 verifier had
already noted as an unresolved question. The Claude run's own security verifier
then flagged its sibling's work: the new range guards let `NaN` through.

Evidence lives in `docs/pipeline-run.md` and `docs/agent-invocations.md` (Claude),
and `docs/cursor-run/` (Cursor).

## Skills

Two rubrics the agents are required to load, listed in each agent's `skills:`
frontmatter and read before the agent starts work:

- **`skills/research-quality-measurement.md`** — grades research A through F with
  explicit conditions, and fixes the structure of `verified-research.md`. Both
  runs independently landed on **B (Sound)**, with deductions for a speculative
  mechanism stated as fact.
- **`skills/unit-tests-FIRST.md`** — Fast, Independent, Repeatable,
  Self-validating, Timely, plus this project's Jest conventions and a pre-report
  checklist.

## AI usage and what I verified myself

The whole point of the homework is agent-written code, so the seeded application,
the agent and skill definitions, and the orchestration were authored with AI, and
every fix and test in the final diff was written by the pipeline agents rather
than by hand. What I checked myself, because agent self-reports are not evidence:

- **Ran each phase in isolation first**, one at a time, before trusting a full
  chained run. Phase 4 is the one that writes to `src/`, so it needed to be
  understood before being let loose.
- **Confirmed which models actually ran.** During bring-up I used Claude's
  `--output-format json` and read `modelUsage`, which reports real model ids and
  token counts. That is how I learned to expect a few dozen incidental
  `claude-haiku` tokens on every phase (Claude Code's own internal classifier) and
  to judge by which model carries the thousands of output tokens.
- **Ran the baseline and final suites myself** in both trees, rather than
  accepting the counts from the reports.
- **Read the security reports against the source.** Both runs' HIGH finding on
  `src/auth.ts` is real and still present, because it was outside the fix scope —
  worth stating plainly rather than implying the pipeline left a clean tree.

## Challenges

**Agents invented their own timestamps.** The first full run produced a plausible,
neatly spaced invocation log — and it was fiction: three phases claimed
`00:00`/`00:10`/`00:20`, and phase 6 was stamped *before* phase 5. A model has no
reliable clock, but will confidently write one. The log now requires the timestamp
to come from `node -e "console.log(new Date().toISOString())"`, and the second run
produced honest timestamps that match the observed 21 minutes. This is the failure
I would have missed by reading the artifact and calling it verified.

**Self-reported models prove nothing.** The dispatch prompt tells an agent which
model it is on, so asking it to confirm that is circular. I briefly built a
verification step around it before replacing it with the tool's own usage data,
and then, once the mapping was established, with a simple start-of-run log.

**Print-mode permissions.** Claude Code in `-p` mode blocked the `npm test` the
gates depend on. Fixed with a scoped allow-list in `.claude/settings.json` that
permits the commands the pipeline needs and explicitly denies `git commit`,
`git push` and `npm publish`.

**The preflight gate proved itself by accident.** My first cursor-agent attempt ran
against a worktree whose `HEAD` included the Claude run's fixes. The pipeline
stopped at preflight, listed the eight dirty paths, and refused — "research
against an already-fixed tree is meaningless." A gate that fires when you didn't
intend to test it is the most convincing kind.

## Documentation

- [`HOWTORUN.md`](HOWTORUN.md) — setup, running the pipeline on each tool, running
  the app, running the tests
- [`AGENTS.md`](AGENTS.md) — the orchestrator
- [`docs/pipeline-run.md`](docs/pipeline-run.md) — the Claude run report
- [`docs/cursor-run/`](docs/cursor-run/) — cross-tool evidence from the Cursor run
- [`docs/screenshots/`](docs/screenshots/) — both run reports, the planning and
  validation prompts, and the generated suite passing
