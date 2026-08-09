# Homework 6: AI-Powered Transaction Processing Pipeline

## 📋 Summary

A batch transaction-processing pipeline for a payments back office, built end-to-end by **four AI workflow
agents** run as a spec-driven chain. Five stages — validation, fraud scoring, compliance, settlement,
reporting — carry each record to a terminal `SETTLED` or `REJECTED` outcome, exchanging JSON files through
`shared/` and writing an append-only audit trail. Results are readable from three surfaces: a CLI
orchestrator, a web dashboard, and a custom MCP server.

The defining design choice: **the agents are domain-blind and reusable.** No agent definition mentions
transactions, currencies, or fraud — domain knowledge lives in `specification.md` (what to build) and
`AGENTS.md` (how to build it), read at run time. Point stage 1 at a different brief and the same chain
builds something else.

📄 **[Presentation (PDF)](https://github.com/konstantin-tkachenko-wildix/gen-ai-software-engineering/blob/homework-6-submission/homework-6/docs/presentation.pdf)** · 📖 **[README](https://github.com/konstantin-tkachenko-wildix/gen-ai-software-engineering/blob/homework-6-submission/homework-6/README.md)** · ▶️ **[HOWTORUN](https://github.com/konstantin-tkachenko-wildix/gen-ai-software-engineering/blob/homework-6-submission/homework-6/HOWTORUN.md)**

## ✅ Tasks Completed

- ✅ **Task 1 — Agent 1: Specification** — `specification.md` (5 sections, 16 Low-Level Tasks), `AGENTS.md`, `/write-spec` skill
- ✅ **Task 2 — Agent 2: Pipeline** — 5 stages (3 required), orchestrator, FastAPI + vanilla-JS dashboard, `research-notes.md`
- ✅ **Task 3 — Agent 3: Skills & Hooks** — `/run-pipeline`, `/validate-transactions`, coverage gate blocking push below 80%
- ✅ **Task 4 — MCP** — `mcp.json` (context7 + pipeline-status), `mcp/server.py` with 2 tools + 1 resource, 5 context7 queries logged
- ✅ **Task 5 — Agent 4: Tests & Docs** — **309 tests at 94.00% coverage**, README (author: Konstantin Tkachenko), HOWTORUN, presentation PDF

Beyond the minimum: 5 stages instead of 3, 94.00% against a 90% target, and a fifth command
`/build-from-spec` that drives the entire four-agent chain in one invocation.

## 🤖 AI Tools Used — Claude Code (Opus 5, Sonnet 5, Haiku 4.5)

Four subagents in `.claude/agents/`, each on a model matched to its job, handing off **by file** — every
agent runs in an isolated context, so anything not written down is lost:

| Stage | Agent | Model | Produces |
|---|---|---|---|
| 1 | `spec-writer` | Opus | `specification.md` |
| 2 | `implementer` | Sonnet | source + `research-notes.md` (context7) |
| 3 | `test-engineer` | Haiku | `tests/` |
| 4 | `doc-writer` | Sonnet | README, HOWTORUN, presentation |

- A **mechanical gate** runs between stages (sections present → `import pipeline` → coverage bar → author
  name), so a defect stops the chain instead of propagating three stages downstream.
- Spec gaps found by an agent are **fixed in the specification and the stage re-run**, never patched in
  code — a requirement living only in source is invisible to later stages.
- **Manually verified, not trusted:** the orchestrator run and every asserted amount; coverage re-measured
  from scratch; an AST scan for `float` usage; `shared/results/`, the audit log, stdout and all API
  responses grepped for unmasked account numbers; both push-gate layers tested blocking *and* allowing.
- `docs/agent-run-log.md` is the per-agent trace, written during the build rather than reconstructed after.

## ⚠️ Challenges Encountered & How They Were Addressed

**A falsely passing test suite** — `mcp/server.py` sat at 0% coverage behind 9 tests that never imported it,
and `[coverage:run]` in `pytest.ini` is config coverage.py never reads, so `pytest --cov` measured the test
files and reported a false 98%. Moved config to `.coveragerc`, imported the real module, re-ran: 94.00% over
source only.

**The coverage gate had a bypass** — a push from the PowerShell tool went through unblocked, because a
`PreToolUse` matcher tests the **tool name**, not the command, and the matcher was `"Bash"`. Broadened to
`Bash|PowerShell`; re-testing with the old matcher proved the **git hook alone** still blocked it, which is
the case for keeping both layers.

**A performance target measurement retired** — an assumed "10,000 records < 60s" proved unreachable (~96s,
mostly `open()` calls under AV scanning) without batching audit writes and weakening the append-per-record
durability the audit objective rests on. Durability kept; bar restated at <120s with the reasoning recorded
in the spec rather than the number quietly deleted.

**Docs asserting untested behaviour** — `uvicorn web_api:app` only resolves from `homework-6/`, and
`mcp.json` is *not* auto-loaded (Claude Code reads only `.mcp.json`). Both were "verified" from the happy
path. Now documented with the exact error text each prevents.

**A destructive check destroyed the test suite** — proving the gate blocks meant removing test modules as
*move → test → restore* in one command; the hook under test interrupted it and the restore never ran. Files
were recovered, and the lesson stands: a restore must not depend on the same command surviving.

## ▶️ How to Verify

```bash
cd homework-6
python -m venv .venv && .venv/Scripts/activate     # Windows; source .venv/bin/activate elsewhere
pip install -r requirements.txt
python scripts/install_hooks.py                    # activates the push-blocking coverage gate

python orchestrator.py                             # 8 transactions -> 5 settled, 3 rejected
python pipeline/validator.py --dry-run             # read-only: 6 valid, 2 invalid, exit 1
python -m pytest                                   # 309 passed, 94.00%
uvicorn web_api:app --reload                       # dashboard at http://127.0.0.1:8000/

claude --mcp-config mcp.json --strict-mcp-config   # then /mcp, /run-pipeline
```

Slash commands live in `homework-6/.claude/commands/`, so Claude Code must be started from `homework-6/`.

## 📸 Screenshots

**Planning — before any agent ran**

![Opening prompt that scoped the homework and led to the four-agent chain design](https://raw.githubusercontent.com/konstantin-tkachenko-wildix/gen-ai-software-engineering/homework-6-submission/homework-6/docs/screenshots/prompt-1.png)

**AI workflow**

![/run-pipeline skill executing](https://raw.githubusercontent.com/konstantin-tkachenko-wildix/gen-ai-software-engineering/homework-6-submission/homework-6/docs/screenshots/skill-run-pipeline.png)

![context7 query and custom MCP tool call](https://raw.githubusercontent.com/konstantin-tkachenko-wildix/gen-ai-software-engineering/homework-6-submission/homework-6/docs/screenshots/mcp-interaction.png)

**Running application**

![Pipeline run terminal output](https://raw.githubusercontent.com/konstantin-tkachenko-wildix/gen-ai-software-engineering/homework-6-submission/homework-6/docs/screenshots/pipeline-run.png)

![Web dashboard showing results](https://raw.githubusercontent.com/konstantin-tkachenko-wildix/gen-ai-software-engineering/homework-6-submission/homework-6/docs/screenshots/frontend.png)

**Tests and the coverage gate**

![Test coverage 94.00%](https://raw.githubusercontent.com/konstantin-tkachenko-wildix/gen-ai-software-engineering/homework-6-submission/homework-6/docs/screenshots/test-coverage.png)

![Coverage gate blocking a push](https://raw.githubusercontent.com/konstantin-tkachenko-wildix/gen-ai-software-engineering/homework-6-submission/homework-6/docs/screenshots/hook-trigger.png)

## 💡 Key Architecture Decisions

- **Stages never call each other** — they exchange JSON files with atomic temp-then-rename writes, so a
  crash mid-stage cannot corrupt another stage's state, and each stage is independently testable.
- **A rejection is a first-class outcome** — it short-circuits to `shared/results/` with a specific reason.
  Verified: all 8 input ids have exactly one terminal file, none dropped.
- **`Decimal` from strings, never `float`** — amounts stay strings in JSON, quantized with explicit
  `ROUND_HALF_UP`. An AST scan confirms zero float literals in the source tree.
- **PII masking lives in one module** — `pipeline/audit.py` is the only log writer and the only masker, so
  it cannot be forgotten at a call site.
- **Two gate layers, one policy** — `scripts/coverage_gate.py` holds the threshold once, invoked by a
  Claude Code hook (fast feedback) and by `.githooks/pre-push` via `core.hooksPath` (actual enforcement,
  shell-agnostic, and the file git runs is the file under review). The gate **fails closed**.
- **Skills are slash commands, not `.claude/skills/`** — `TASKS.md` names `.../commands/` in every path it
  gives. Mirroring them as `SKILL.md` created duplicate `/` entries for no gain, and auto-triggering is a
  hazard for `/build-from-spec`, which regenerates the whole tree.
- **One `mcp.json`, no `.mcp.json` copy** — a stale duplicate fails silently; a missing `--mcp-config` flag
  fails loudly. The launch command is documented instead.
