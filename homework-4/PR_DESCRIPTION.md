# Homework 4: Multi-Agent Bug-Fixing Pipeline

## 📋 Summary

A **six-agent pipeline** that takes a symptoms-only bug report and carries it to a fixed, security-reviewed, tested codebase from a **single command** (`npm run ai:pipeline:claude`, or `:cursor` / `:codex` / `:opencode`), with no manual step between phases. Each agent runs in its own subprocess on its own **explicitly chosen model**: a frontier model for the two adversarial phases (research verification, security review), a cheap one for mechanical work (applying a literal plan, scaffolding tests).

It operates on `receipt-split`, a dependency-free TypeScript CLI in `src/` seeded with two logic bugs and two security holes. Its baseline suite of 17 tests passes *with the bugs present* — a suite that already caught them would leave the pipeline nothing to find.

**Verified end to end on two tools**, each from the clean buggy baseline, the second in an isolated `git worktree` so it could not see the first's output:

| | Claude Code | Cursor CLI |
|---|---|---|
| Wall clock | ~16 min | ~21 min |
| Research quality (phase 2) | B (Sound) — PASS | B (Sound) — PASS |
| Changes applied (phase 4) | 5 across 4 files | 3 across 3 files |
| Security findings (phase 5) | 1 HIGH, 2 MEDIUM, 3 LOW, 1 INFO | 1 HIGH, 1 MEDIUM, 3 LOW, 1 INFO |
| Tests | 17 → **33** green | 17 → **31** green |
| Model fallbacks | none | none |

## ✅ Tasks Completed

- ✅ **Task 1: Bug Research Verifier** — verifies every `file:line` and snippet against real source; gates the pipeline on `Result: PASS`
- ✅ **Task 1.2: Research-quality skill** — A–F levels with explicit conditions; both runs independently graded **B (Sound)**
- ✅ **Task 2: Bug Fixer** — the only agent permitted to write `src/`; runs the suite after each change, gated on `Overall Status: COMPLETE`
- ✅ **Task 3: Security Verifier** — report-only, no code edits; severity + `file:line` + remediation per finding
- ✅ **Task 4: Unit Test Generator** — the only agent permitted to write `tests/`; scoped to changed code
- ✅ **Task 4.2: FIRST skill** — F/I/R/S/T plus this project's Jest conventions and a pre-report checklist
- ✅ **Task 5: Sample application** — `receipt-split`, 2 bugs + 2 security issues, all reported symptoms resolved after the run
- ✅ **Two agents beyond the required four** — `bug-researcher` and `bug-planner`, so the pipeline starts from a report that names no files or line numbers
- ✅ **Single-command execution on four tools** — Claude Code, Cursor CLI, Codex CLI, OpenCode

## 🎯 Model Selection

| Tier | Agents | Claude | Cursor | Codex | OpenCode |
|---|---|---|---|---|---|
| deep-reasoning | research-verifier, security-verifier | `opus` | `claude-opus-5-thinking-high` | `gpt-5.6-sol` | `anthropic/claude-opus-5` |
| balanced | bug-researcher, bug-planner | `sonnet` | `claude-sonnet-5-medium` | `gpt-5.6-terra` | `anthropic/claude-sonnet-5` |
| fast-cheap | bug-fixer, unit-test-generator | `haiku` | `composer-2.5` | `gpt-5.4-mini` | `anthropic/claude-haiku-4-5` |

The verifier and security reviewer get the frontier model because they are the two phases where being *convincing* and being *right* come apart — a cheap model rubber-stamps plausible research, which makes the gate worthless. The fixer is deliberately cheap: every decision was made upstream and the plan contains literal before/after blocks. Per-agent reasoning is in each `model_rationale` frontmatter; preflight cross-checks the adapter tables against it and stops on any disagreement.

## 🤖 AI Tools Used — Claude Code (Opus 5 / Sonnet 5 / Haiku 4.5), Cursor CLI (Opus 5 Thinking / Sonnet 5 / Composer 2.5)

Every fix and generated test in this diff was written by the pipeline agents, not by hand. What I verified myself, because agent self-reports are not evidence:

- **Ran each phase in isolation first** before trusting a chained run — phase 4 writes to `src/`, so it needed to be understood before being let loose
- **Confirmed which models actually ran** via Claude's `--output-format json` → `modelUsage`, which reports real model ids and token counts (and revealed the few dozen incidental `haiku` tokens Claude Code's internal classifier adds to every phase)
- **Ran the baseline and final suites myself** in both trees rather than accepting the reports' counts
- **Read both security reports against the source** — the HIGH finding on `src/auth.ts` is real and still present, because it was outside the fix scope
- **Had a separate agent validate the branch against `TASKS.md`** rather than self-certifying

## ⚠️ Challenges Encountered & How They Were Addressed

**Agents invented their own timestamps.** The first run's invocation log looked plausible and was fiction — three phases claimed `00:00`/`00:10`/`00:20`, and phase 6 was stamped *before* phase 5. The log now requires the timestamp to come from `node -e "console.log(new Date().toISOString())"`; the second run's times match the observed 21 minutes.

**Self-reported models prove nothing.** The dispatch prompt tells an agent which model it is on, so asking it to confirm that is circular. Replaced with the tool's own usage data during bring-up, then with a simple start-of-run log.

**Print-mode permissions.** Claude Code `-p` blocked the `npm test` the gates depend on. Fixed with a scoped allow-list in `.claude/settings.json` that denies `git commit`, `git push` and `npm publish`.

**The preflight gate proved itself by accident.** My first cursor-agent attempt ran against a worktree whose `HEAD` already had the Claude fixes; the pipeline stopped, listed the dirty paths and refused to research an already-fixed tree.

**Two tools, two defensible fixes.** On the unbounded discount, Claude threw a `RangeError` and exited 1; Cursor clamped to `[0, 100]`. The plan left the policy open — which the phase-2 verifier had already flagged. Claude's security verifier then caught that its sibling's new guards let `NaN` through.

## ▶️ How to Verify

```bash
cd homework-4
npm install
npm test                                              # 33 tests, 5 suites, green
npx tsx src/index.ts split --total 10.00 --people 3   # shares now sum back to the total
npx tsx src/index.ts split --total 20.00 --people 2 --discount 150   # rejected, exit 1

cat docs/agent-invocations.md                         # 6 rows, ascending times, 3 distinct models
cat docs/pipeline-run.md                              # per-phase models, gates, final suite
cat docs/cursor-run/pipeline-run.md                   # the same run on a different tool
```

To run the pipeline yourself, revert `src/` and `tests/` to the pre-pipeline commit (`285cc22` — preflight refuses a dirty tree) and run `npm run ai:pipeline:claude`. Expect 15–25 minutes. Full instructions in [`homework-4/HOWTORUN.md`](HOWTORUN.md).

## 📸 Screenshots

**Pipeline runs — six agents, three model tiers, every gate passed:**

![Claude Code run report: phases 1-6 with model per phase and gate results](https://raw.githubusercontent.com/konstantin-tkachenko-wildix/gen-ai-software-engineering/homework-4-submission/homework-4/docs/screenshots/claude-pipeline-log-1.png)

![Cursor CLI run report with cursor-specific model ids and real per-agent invocation timestamps](https://raw.githubusercontent.com/konstantin-tkachenko-wildix/gen-ai-software-engineering/homework-4-submission/homework-4/docs/screenshots/cursor-pipeline-log-1.png)

**AI workflow:**

![Planning prompt, and the decision to keep one agent definition instead of duplicating per tool](https://raw.githubusercontent.com/konstantin-tkachenko-wildix/gen-ai-software-engineering/homework-4-submission/homework-4/docs/screenshots/prompt-1.png)

![Validating the finished branch task-by-task against TASKS.md](https://raw.githubusercontent.com/konstantin-tkachenko-wildix/gen-ai-software-engineering/homework-4-submission/homework-4/docs/screenshots/prompt-2.png)

**Tests:**

![Generated suite green: 33 tests across 5 suites](https://raw.githubusercontent.com/konstantin-tkachenko-wildix/gen-ai-software-engineering/homework-4-submission/homework-4/docs/screenshots/test-run-1.png)

## 💡 Key Architecture Decisions

- **`AGENTS.md` owns *when*, `agents/*.agent.md` own *who* and *which model*, `adapters/*.md` own *how*** — adding a fifth tool is one markdown file and no agent changes
- **One agent definition, never duplicated per tool** — copies in `.claude/agents/`, `.cursor/agents/` etc. would be six files drifting in four places
- **No environment variables** — an earlier design threaded `HW4_TOOL` / `HW4_MODEL_<AGENT>` through `cross-env`, duplicating information the orchestrator can read from a file
- **Prompt-based recursion guard** — most CLIs dispatch a phase as a subprocess that re-reads `AGENTS.md`, so without it phase 1 would start its own six-phase pipeline
- **Gates, not suggestions** — a failed gate stops the pipeline, and the orchestrator is explicitly forbidden from doing the failed agent's work itself
- **Exclusive write permissions** — only the fixer writes `src/`, only the test generator writes `tests/`, the security verifier writes no code, so every change is attributable to exactly one agent
- **Symptoms-only bug report** — `bug-context.md` names no files or line numbers, so phase 1 has real research to do and phase 2 has something real to verify
