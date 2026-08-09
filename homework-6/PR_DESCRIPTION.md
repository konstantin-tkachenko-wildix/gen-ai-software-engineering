# Homework 6 — Final Capstone: AI-Powered Transaction Processing Pipeline

## 📋 Summary

A batch transaction-processing pipeline for a payments back office, built end-to-end by **four AI workflow
agents** running as a spec-driven chain. Raw transactions enter as JSON; five independent stages —
validation, fraud scoring, compliance screening, settlement, reporting — carry each one to a terminal
`SETTLED` or `REJECTED` outcome, with every decision written to an append-only audit trail. Three surfaces
read the results: a CLI orchestrator, a web dashboard, and a custom MCP server.

The headline design decision: **the four agents are domain-blind and reusable.** No agent definition
mentions transactions, currencies, fraud or settlement. Domain knowledge lives in `specification.md` (what
to build) and `AGENTS.md` (how to build it); the agents read those at run time. Point stage 1 at a
different brief and the same chain produces a different system — which was tested, not assumed (see
*Reusability* below).

📄 **[Presentation (PDF)](https://github.com/konstantin-tkachenko-wildix/gen-ai-software-engineering/blob/homework-6-submission/homework-6/docs/presentation.pdf)** — architecture, stages, demo, lessons learned.

---

## ✅ Tasks Completed

| Task | Deliverable | Status |
|---|---|---|
| 1 — Agent 1: Specification | `specification.md` (5 sections, 16 Low-Level Tasks), `AGENTS.md`, `/write-spec` skill | ✅ |
| 2 — Agent 2: Pipeline | 5 stages, orchestrator, web dashboard, `research-notes.md` (5 context7 queries) | ✅ |
| 3 — Agent 3: Skills & Hooks | `/run-pipeline`, `/validate-transactions`, coverage gate blocking push below 80% | ✅ |
| 4 — MCP Integration | `mcp.json` (context7 + pipeline-status), `mcp/server.py` with 2 tools + 1 resource | ✅ |
| 5 — Agent 4: Tests & Docs | 309 tests at **94.00%** coverage, `README.md`, `HOWTORUN.md`, `docs/presentation.pdf` | ✅ |

**Exceeds the minimum:** 5 pipeline stages (3 required), 94.00% coverage (80% gate, 90% target), and a
fifth slash command — `/build-from-spec`, which drives the whole four-agent chain in one invocation.

---

## 🤖 The Four-Agent Chain

| # | Agent | Model | Reads | Writes |
|---|---|---|---|---|
| 1 | `spec-writer` | Opus | brief, template, `AGENTS.md` | `specification.md` |
| 2 | `implementer` | Sonnet | `specification.md`, `AGENTS.md` | source, `research-notes.md` |
| 3 | `test-engineer` | Haiku | `specification.md`, source | `tests/`, `.coveragerc` |
| 4 | `doc-writer` | Sonnet | `specification.md`, source, coverage | `README.md`, `HOWTORUN.md`, presentation |

Run the whole chain with `/build-from-spec briefs/transaction-pipeline.md [--one-shot]`.

**Handoff is by file, not by conversation.** Each agent runs in an isolated context and sees nothing of the
previous agent's reasoning — so a decision that isn't written to a file is a decision the next agent never
learns. That constraint is what forces the specification to be complete, and it is why the agents can stay
domain-blind.

**Gates between stages.** The driver runs a mechanical check after each agent — spec sections present →
`import pipeline` succeeds → coverage meets the spec's bar → README carries the author name. A failed gate
stops the chain rather than letting a defect propagate three stages downstream.

`docs/agent-run-log.md` is the factual trace: what each agent read, wrote, looked up, and could not resolve
— written during the build by the agents themselves.

---

## ⚠️ Challenges Encountered & How They Were Addressed

**1. Agent 3 hit the gate with a falsely passing suite.** The first test run reported 87% against a 90% bar,
but the real problems were worse than the number. `mcp/server.py` sat at **0% coverage behind 9 passing
tests** that never imported the module. And `[coverage:run]` in `pytest.ini` is config that coverage.py
never reads, so a bare `pytest --cov` measured the *test files themselves* and reported a **false 98%** — a
push gate reading that figure would have waved through a build that should fail. Fixed by moving config to
`.coveragerc`, importing the real MCP module, and adding tests that assert on returned values. Now 94.00%,
measured over source only.

**2. Agent 2 reported 7 specification gaps rather than inventing requirements.** Validator rule ordering was
self-contradictory (decimal-places-vs-minor-unit ran before the currency was known to exist); `compliance_flags`
was ambiguous between "not screened" and "screened clean"; the audit vocabulary omitted `SETTLED`. Each was
fixed **in the specification and the stage re-run**, never patched in code — a requirement that lives only
in source is invisible to stages 3 and 4.

**3. A performance target the measurement retired.** Stage 1 invented an assumed "10,000 records < 60s"
bar the brief never asked for. Real figure: ~96s, of which ~83s is 51,262 `open()` calls under real-time
AV scanning. Two algorithmic wastes were removed (107s → 96s); the rest is inherent to the spec-mandated
file-per-record architecture. Closing the gap needed batched audit writes, which weaken the
append-per-record durability the audit objective rests on. **Durability was kept**, the bar restated at
<120s, and the reasoning recorded in the spec rather than the number quietly deleted.

**4. Adding a feature broke the coverage bar — and the chain caught it.** Adding the `--dry-run` CLI dropped
coverage from 93.81% to 86.88%. Agent 2 reported the regression instead of writing its own tests (not its
role) or staying quiet; stage 3 re-ran and restored 94.00%.

---

## 🔁 Reusability — Tested, Not Assumed

The claim that the agents are reusable is only worth making if it is checked:

- **Domain-blindness grep** over `.claude/agents/*.md` for `transaction|fraud|currency|TXN|settle|complian|payment|account` → **zero matches**.
- **Swap test:** a throwaway brief for an unrelated domain (a Markdown link checker) run through the same
  `spec-writer` with **no edits to any agent definition** → a valid 271-line spec, 12 Low-Level Tasks,
  12/12 naming both a file and a function, zero domain bleed. The agent even detected that the scratch
  project had no `AGENTS.md`, recorded that as an assumption, and chose its own conventions.

**The swap test found a real defect**, which is the point of running it: the second spec used
`**File to CREATE:**` (bolded) where the first used the literal label, and the stage-1 gate greps for those
literals — so a correct spec would have failed its gate. Fixed at both ends: the agent definition now
states the labels are literal and unadorned, and the gate matches tolerantly. That bug is invisible to a
chain only ever run against the brief it was developed on.

---

## ▶️ How to Verify

```bash
cd homework-6
python -m venv .venv && .venv/Scripts/activate     # Windows; use source .venv/bin/activate elsewhere
pip install -r requirements.txt
python scripts/install_hooks.py                    # installs the push-blocking coverage gate

python orchestrator.py                             # 8 transactions -> 5 settled, 3 rejected
python pipeline/validator.py --dry-run             # read-only: 6 valid, 2 invalid, exit 1
python -m pytest                                   # 309 passed, 94.00% coverage

uvicorn web_api:app --reload                       # dashboard at http://127.0.0.1:8000/
```

Slash commands resolve from `homework-6/.claude/commands/`, so **start Claude Code from `homework-6/`** for
`/build-from-spec`, `/write-spec`, `/run-pipeline` and `/validate-transactions`.

Full step-by-step in **[HOWTORUN.md](https://github.com/konstantin-tkachenko-wildix/gen-ai-software-engineering/blob/homework-6-submission/homework-6/HOWTORUN.md)**.

---

## 🔌 MCP Usage

**context7** (consumed by Agent 2 during code generation — 5 queries, all logged in
[`research-notes.md`](https://github.com/konstantin-tkachenko-wildix/gen-ai-software-engineering/blob/homework-6-submission/homework-6/research-notes.md)):

| Query | Library ID | Applied |
|---|---|---|
| FastAPI static file serving | `/websites/fastapi_tiangolo` | `StaticFiles` mounted at root with `html=True`; `JSONResponse` error bodies |
| MCP Python SDK server API | `/modelcontextprotocol/python-sdk` | `@mcp.tool()` / `@mcp.resource()` decorators, `mcp.run()` stdio default |
| Static resource URIs | `/websites/py_sdk_modelcontextprotocol_io_v2` | Non-templated URI form for `pipeline://summary` |

A finding worth recording: current SDK docs show FastMCP renamed to `MCPServer`, but the installed
`mcp` 1.20.0 still exports `mcp.server.fastmcp.FastMCP` — so the code imports what actually exists rather
than what the docs describe. That is precisely the class of drift context7 is meant to surface.

**pipeline-status** (custom FastMCP server, `mcp/server.py`): tools `get_transaction_status(transaction_id)`
and `list_pipeline_results()`, plus resource `pipeline://summary`.

---

## 📸 Screenshots

| | |
|---|---|
| **Pipeline run** — full terminal output | ![pipeline-run](https://raw.githubusercontent.com/konstantin-tkachenko-wildix/gen-ai-software-engineering/homework-6-submission/homework-6/docs/screenshots/pipeline-run.png) |
| **Front-end** — dashboard showing results | ![frontend](https://raw.githubusercontent.com/konstantin-tkachenko-wildix/gen-ai-software-engineering/homework-6-submission/homework-6/docs/screenshots/frontend.png) |
| **Test coverage** — 94.00%, 309 tests | ![test-coverage](https://raw.githubusercontent.com/konstantin-tkachenko-wildix/gen-ai-software-engineering/homework-6-submission/homework-6/docs/screenshots/test-coverage.png) |
| **`/run-pipeline` skill** executing | ![skill-run-pipeline](https://raw.githubusercontent.com/konstantin-tkachenko-wildix/gen-ai-software-engineering/homework-6-submission/homework-6/docs/screenshots/skill-run-pipeline.png) |
| **Coverage gate hook** blocking a push | ![hook-trigger](https://raw.githubusercontent.com/konstantin-tkachenko-wildix/gen-ai-software-engineering/homework-6-submission/homework-6/docs/screenshots/hook-trigger.png) |
| **MCP** — context7 query + custom tool call | ![mcp-interaction](https://raw.githubusercontent.com/konstantin-tkachenko-wildix/gen-ai-software-engineering/homework-6-submission/homework-6/docs/screenshots/mcp-interaction.png) |

---

## 💡 Key Architecture Decisions

**Stages never call each other.** They exchange JSON files through `shared/{input,processing,output,results}`
with atomic temp-file-then-rename writes. A crash mid-stage cannot corrupt another stage's state, and a
reader never sees a half-written file. It also means each stage is independently testable and independently
rerunnable.

**A rejected transaction is a first-class outcome.** It short-circuits to `shared/results/` with a specific,
actionable reason and stops. Nothing is silently dropped — verified by asserting that all 8 input ids have
exactly one terminal result file.

**`Decimal` from strings, never `float`.** Amounts arrive as strings and stay strings in JSON, converted at
the boundary and quantized with explicit `ROUND_HALF_UP`. An AST scan confirms zero float literals or
`float()` calls in the source tree.

**PII masking lives in exactly one place.** `pipeline/audit.py` is the only writer of the audit log and the
only place accounts are masked, so masking cannot be forgotten at a call site. Verified: no unmasked
`ACC-nnnn` and no `description` value appears in `shared/results/`, the audit log, stdout, or any API
response. Raw values do exist transiently in `shared/output/` intermediate payloads — compliance needs
`source_account` to detect same-account structuring — which is why only `shared/results/` is served outward.

**Two coverage gates, one policy.** `scripts/coverage_gate.py` holds the threshold once and is invoked both
by a Claude Code `PreToolUse` hook (blocks `git push` inside Claude Code, exit 2) and by the versioned git
hook at `.githooks/pre-push`, activated with `core.hooksPath` so the file git runs is the reviewable file
itself, with no copy in `.git/hooks/` to drift. The gate **fails closed**: if coverage cannot be measured,
the push is blocked rather than allowed.

The two layers are not redundant, and testing proved it. The Claude hook matches on **tool name**, so an
early `matcher: "Bash"` left `PowerShell(git push ...)` completely ungated — a push went straight through.
The git hook caught that same push regardless, because git invokes it itself, no matter which tool, shell,
or terminal issued the command. The matcher is now `Bash|PowerShell`, but it will always be a list of tools
someone remembered; the git hook is the layer that does not depend on remembering.
