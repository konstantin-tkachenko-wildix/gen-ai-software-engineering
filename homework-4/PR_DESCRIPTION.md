# Homework 4: Multi-Agent Bug-Fixing Pipeline

## 📋 Summary

A **six-agent pipeline** that takes a bug report written in user language and
carries it all the way to a fixed, security-reviewed, tested codebase — from a
**single command**, with no manual step between phases:

```bash
npm run ai:pipeline:claude     # or :cursor, :codex, :opencode
```

Each agent runs in its own subprocess on its own **explicitly chosen model**, so a
frontier model does the adversarial reasoning (research verification, security
review) while a cheap model does the mechanical work (applying a literal plan,
scaffolding tests against a rubric).

The pipeline operates on `receipt-split`, a small dependency-free TypeScript CLI in
`src/` with **two seeded logic bugs and two seeded security holes**. Its baseline
suite of 17 tests passes *with the bugs present*, which is the point — a suite that
already caught them would leave the pipeline nothing to find.

**Verified end to end on two different tools**, each from the clean buggy baseline,
the second in an isolated `git worktree` so it could not see the first run's output:

| | Claude Code | Cursor CLI |
|---|---|---|
| Wall clock | ~16 min | ~21 min |
| Research quality (phase 2) | B (Sound) — PASS | B (Sound) — PASS |
| Changes applied (phase 4) | 5 across 4 files | 3 across 3 files |
| Security findings (phase 5) | 1 HIGH, 2 MEDIUM, 3 LOW, 1 INFO | 1 HIGH, 1 MEDIUM, 3 LOW, 1 INFO |
| Tests | 17 → **33** green | 17 → **31** green |
| Model fallbacks | none | none |

## ✅ Tasks Completed

- ✅ **Task 1: Bug Research Verifier** — `agents/research-verifier.agent.md`; verifies every `file:line` and snippet against real source, gates the pipeline on `Result: PASS`
- ✅ **Task 1.2: Research-quality skill** — `skills/research-quality-measurement.md`, A–F levels with explicit conditions; both runs independently graded **B (Sound)**
- ✅ **Task 2: Bug Fixer** — `agents/bug-fixer.agent.md`; the only agent permitted to write `src/`, runs the suite after each change, gated on `Overall Status: COMPLETE`
- ✅ **Task 3: Security Vulnerabilities Verifier** — `agents/security-verifier.agent.md`; report-only, no code edits, severity + `file:line` + remediation per finding
- ✅ **Task 4: Unit Test Generator** — `agents/unit-test-generator.agent.md`; the only agent permitted to write `tests/`, scoped to changed code
- ✅ **Task 4.2: FIRST skill** — `skills/unit-tests-FIRST.md`, plus this project's Jest conventions and a pre-report checklist
- ✅ **Task 5: Sample mini application** — `receipt-split` CLI, 2 bugs + 2 security issues, runnable in two commands, all resolved after the run
- ✅ **Plus two agents beyond the required four** — `bug-researcher` and `bug-planner`, so the pipeline starts from a symptoms-only report rather than pre-supplied research
- ✅ **Single-command execution on four tools** — Claude Code, Cursor CLI, Codex CLI, OpenCode

## 🏗️ How It Is Put Together

```
AGENTS.md                    # orchestrator: WHEN things run. No agent text, no tool commands.
agents/*.agent.md            # WHO each agent is + WHICH model. One definition, never duplicated.
adapters/{claude,cursor,codex,opencode}.md   # HOW this CLI dispatches a phase
skills/                      # rubrics agents must load before starting
context/bugs/001-.../        # the symptoms-only bug report + every artifact the run produces
```

Three decisions worth calling out:

**One definition per agent, never duplicated per tool.** The obvious approach —
copy the agents into `.claude/agents/`, `.cursor/agents/` and so on — means six
files drifting in four places. The six `agents/*.agent.md` files are the only
source of truth; each tool reaches them through a thin adapter describing only what
is genuinely tool-specific.

**No environment variables.** An earlier design threaded `HW4_TOOL` and
`HW4_MODEL_<AGENT>` through `cross-env`, which duplicated information and added a
dependency to express what the orchestrator can already read from a file.

**A recursion guard.** Most CLIs dispatch a phase as a subprocess that re-reads
`AGENTS.md`, so without a guard phase 1 would start its own six-phase pipeline.
Rule 1 restricts orchestration to the exact trigger prompt.

## 🎯 Model Selection

Three tiers, assigned by what the phase actually demands. Full reasoning lives in
each agent's `model_rationale` frontmatter.

| Tier | Agents | Claude | Cursor | Codex | OpenCode |
|---|---|---|---|---|---|
| deep-reasoning | research-verifier, security-verifier | `opus` | `claude-opus-5-thinking-high` | `gpt-5.6-sol` | `anthropic/claude-opus-5` |
| balanced | bug-researcher, bug-planner | `sonnet` | `claude-sonnet-5-medium` | `gpt-5.6-terra` | `anthropic/claude-sonnet-5` |
| fast-cheap | bug-fixer, unit-test-generator | `haiku` | `composer-2.5` | `gpt-5.4-mini` | `anthropic/claude-haiku-4-5` |

The verifier and the security reviewer get the frontier model because they are the
two phases where being *convincing* and being *right* come apart: a cheap model
rubber-stamps plausible research, which makes the gate worthless, and a missed
critical finding is the most expensive failure the pipeline can produce. The fixer
is deliberately cheap — every decision was already made and verified upstream, the
plan contains literal before/after blocks, and a cheap model is less likely to
wander off-plan and "improve" things nobody asked for.

Preflight cross-checks each adapter's mapping table against the agent frontmatter
and stops on any disagreement, so a stale model id fails loudly instead of silently
downgrading a phase.

## 🤖 AI Tools Used

Claude Code (Opus 5 / Sonnet 5 / Haiku 4.5) and Cursor CLI (Claude Opus 5 Thinking
/ Sonnet 5 / Composer 2.5). Every fix and every generated test in this diff was
written by the pipeline agents, not by hand.

What I verified myself, because agent self-reports are not evidence:

- **Ran each phase in isolation first**, before trusting a chained run — phase 4 is
  the one that writes to `src/`, so it needed to be understood before being let loose
- **Confirmed which models actually ran** using Claude's `--output-format json` and
  its `modelUsage` field, which reports real model ids and token counts. That is how
  I learned to expect a few dozen incidental `claude-haiku` tokens on every phase
  (Claude Code's own internal classifier) and to judge by which model carries the
  thousands of output tokens
- **Ran the baseline and final suites myself** in both trees rather than accepting
  the counts in the reports
- **Read both security reports against the source.** The HIGH finding on
  `src/auth.ts` is real and still present, because it was outside the fix scope —
  worth stating plainly rather than implying the pipeline left a spotless tree

## ⚠️ Challenges Encountered & How They Were Addressed

**Agents invented their own timestamps.** The first full run produced a plausible,
neatly spaced invocation log — and it was fiction: three phases claimed
`00:00`/`00:10`/`00:20`, and phase 6 was stamped *before* phase 5. A model has no
reliable clock but will confidently write one. The log now requires the timestamp to
come from `node -e "console.log(new Date().toISOString())"`, and the second run
produced honest timestamps matching the observed 21 minutes. This is exactly the
failure I would have missed by reading the artifact and calling it verified.

**Self-reported models prove nothing.** The dispatch prompt tells an agent which
model it is on, so asking it to confirm that is circular. I replaced a
self-report verification step with the tool's own usage data during bring-up, and
then, once the mapping was established, with a simple start-of-run log.

**Print-mode permissions.** Claude Code in `-p` mode blocked the `npm test` the
gates depend on. Fixed with a scoped allow-list in `.claude/settings.json` that
permits what the pipeline needs and explicitly denies `git commit`, `git push` and
`npm publish`.

**The preflight gate proved itself by accident.** My first cursor-agent attempt ran
against a worktree whose `HEAD` already contained the Claude run's fixes. The
pipeline stopped at preflight, listed the eight dirty paths and refused —
"research against an already-fixed tree is meaningless." A gate that fires when you
weren't trying to test it is the most convincing kind.

**Two tools, two defensible fixes.** On the unbounded discount, Claude's fixer threw
a `RangeError` and added CLI handling to exit 1; Cursor's fixer clamped the
percentage into `[0, 100]`. Neither is wrong — the plan left the policy open, which
the phase-2 verifier had already flagged as an unresolved question. Claude's own
security verifier then caught a gap in its sibling's work: the new range guards let
`NaN` through.

## ▶️ How to Verify

```bash
cd homework-4
npm install
npm test                                              # 33 tests, 5 suites, green
npx tsx src/index.ts split --total 10.00 --people 3   # shares now sum back to the total

cat docs/agent-invocations.md                         # 6 rows, ascending times, 3 distinct models
cat docs/pipeline-run.md                              # per-phase models, gates, final suite
cat docs/cursor-run/pipeline-run.md                   # the same run on a different tool
```

To run the pipeline yourself, revert `src/` and `tests/` to the pre-pipeline commit
(preflight refuses a dirty tree) and run `npm run ai:pipeline:claude`. Expect 15–25
minutes. Full instructions in [`homework-4/HOWTORUN.md`](HOWTORUN.md).

## 📸 Screenshots

**Pipeline run:**

![Single command starting all six agents in order](https://raw.githubusercontent.com/konstantin-tkachenko-wildix/gen-ai-software-engineering/homework-4-submission/homework-4/docs/screenshots/pipeline-run.png)

![Agent invocation log — six phases, three model tiers](https://raw.githubusercontent.com/konstantin-tkachenko-wildix/gen-ai-software-engineering/homework-4-submission/homework-4/docs/screenshots/agent-invocations.png)

**Fixes applied:**

![Bug fixer diff and fix-summary.md](https://raw.githubusercontent.com/konstantin-tkachenko-wildix/gen-ai-software-engineering/homework-4-submission/homework-4/docs/screenshots/fixes.png)

**Security scan:**

![Security report with severities and file:line references](https://raw.githubusercontent.com/konstantin-tkachenko-wildix/gen-ai-software-engineering/homework-4-submission/homework-4/docs/screenshots/security-report.png)

**Unit tests:**

![Generated suite green — 33 tests across 5 suites](https://raw.githubusercontent.com/konstantin-tkachenko-wildix/gen-ai-software-engineering/homework-4-submission/homework-4/docs/screenshots/tests.png)

## 💡 Key Design Decisions

- **`AGENTS.md` owns *when*, agent files own *who* and *which model*, adapters own *how*** — so adding a fifth tool is one new markdown file and no changes to any agent
- **Gates, not suggestions** — a phase that fails its gate stops the pipeline; the orchestrator is explicitly forbidden from doing a failed agent's work itself
- **Exclusive write permissions** — only the fixer writes `src/`, only the test generator writes `tests/`, and the security verifier writes no code at all, so any change is attributable to exactly one agent
- **Symptoms-only bug report** — `bug-context.md` names no files and no line numbers, so phase 1 has real research to do and phase 2 has something real to verify
- **A baseline suite that passes with the bugs present** — otherwise the pipeline would just be re-running a failing test
- **Prompt-based recursion guard instead of environment variables** — works identically across all four CLIs with no dependency and nothing to keep in sync
