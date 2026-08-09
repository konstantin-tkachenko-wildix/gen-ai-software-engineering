# Transaction Processing Pipeline

**Created by:** Konstantin Tkachenko

## What this is

A batch transaction-processing pipeline for a payments back office. It takes a JSON file of raw
transactions and drives every one of them through five independent stages — validation, fraud
scoring, compliance screening, settlement, and reporting — until each reaches a terminal outcome of
`SETTLED` or `REJECTED`. Nothing is guessed at: a malformed record is rejected with a specific,
actionable reason; a settled amount is computed with `decimal.Decimal` and a fixed FX table, never
`float`; and every decision any stage makes is written to an append-only audit log before the pipeline
moves on, so the whole run can be reconstructed later without re-opening a single payload file.

The pipeline exists because "run some transactions through some rules" is a deceptively small
sentence. Money-movement code has to survive a currency nobody expected (`XYZ`), an amount with the
wrong sign (`-100.00`), two transfers from the same account that individually look fine but together
look like structuring, and a stage that crashes halfway through a write. This project's design answers
each of those directly: stages never call each other, they only exchange files, so a crash in one
stage can never corrupt another's state, and a rejected transaction always lands in
`shared/results/` with a reason instead of vanishing.

## The five stages, plus shared helpers

- **`validator`** (`pipeline/validator.py`) — checks each record against ten ordered rules (required
  fields, decimal-parseable positive amount, ISO 4217 currency, decimal places within the currency's
  minor unit, well-formed timestamp, recognised transaction type/channel/country) and rejects on the
  first failure; survivors get a computed `amount_usd`.
- **`fraud_detector`** (`pipeline/fraud_detector.py`) — assigns an additive integer `risk_score`
  (0-100) from named rules (high-value tier, near-threshold, unusual timing, cross-border, channel)
  and a `risk_band`; `CRITICAL` rejects, `HIGH` flags and continues.
- **`compliance`** (`pipeline/compliance.py`) — screens the whole batch at once (it needs cross-record
  visibility) for CTR reporting duty, possible structuring, a same-account structuring pattern, and
  restricted destinations; the first two are flags only, the last two reject.
- **`settlement`** (`pipeline/settlement.py`) — computes the fee by transaction type, converts to USD
  at the fixed FX rate, and quantizes to the settlement currency's minor unit with `ROUND_HALF_UP`;
  rejects only when the fee would exceed the amount.
- **`reporting`** (`pipeline/reporting.py`) — reads the terminal files in `shared/results/` (never the
  intermediate stage outputs) and writes `run-summary.json`; it never changes a transaction's status.
- **Shared helpers**: `pipeline/config.py` (the single source of currency, fee, and threshold
  reference data), `pipeline/audit.py` (the only writer of the audit log and the only place account
  numbers are masked), `pipeline/envelope.py` (the inter-stage message envelope and atomic
  temp-file-then-rename I/O).

## Architecture

Stages never call each other. They communicate only by reading and writing JSON files under
`shared/`, which the orchestrator deletes and recreates on every run:

```
sample-transactions.json
        |
        v
 orchestrator.py  --writes-->  shared/input/transactions.json
        |
        v
 [ validator ]  --reads shared/input/transactions.json
      |   \--writes shared/output/validated.json (survivors)
      |    \--writes shared/results/<TXN_ID>.json (rejections; short-circuit, stop here)
      v
 [ fraud_detector ]  --reads shared/output/validated.json
      |   \--writes shared/output/scored.json (survivors)
      |    \--writes shared/results/<TXN_ID>.json (CRITICAL rejections)
      v
 [ compliance ]  --reads shared/output/scored.json (whole batch, cross-record)
      |   \--writes shared/output/screened.json (survivors)
      |    \--writes shared/results/<TXN_ID>.json (rejections)
      v
 [ settlement ]  --reads shared/output/screened.json
      |   \--writes shared/output/settled.json
      \----writes shared/results/<TXN_ID>.json (every survivor: settlement is terminal)
      v
 [ reporting ]  --reads shared/results/*.json (terminal files only, not the stage outputs)
           \--writes shared/results/run-summary.json

  Every stage, on every transaction it touches, also appends one line to
  shared/audit/audit-log.jsonl (append-only, never rewritten) via pipeline/audit.py.

  shared/processing/ holds the temp files each atomic write uses before it is renamed into place;
  a reader never observes a half-written file.

        shared/results/*.json  ------> web_api.py (FastAPI)  -> frontend/ dashboard
                               \------> mcp/server.py (FastMCP) -> get_transaction_status,
                                                                    list_pipeline_results,
                                                                    pipeline://summary

  All three surfaces only read shared/; none of them recomputes a decision.
```

## Tech stack

Versions as pinned in `requirements.txt` (compatible ranges, not exact pins):

| What | Version range | Why it's here |
|---|---|---|
| Python | 3.11+ (developed and verified on 3.13.2) | Runtime; `pipeline/` itself uses only the standard library so stages stay testable without the web/MCP extras. |
| fastapi | `>=0.115,<1.0` | Backs `web_api.py` — the `/api/run`, `/api/summary`, `/api/results` endpoints and static-file mount for the dashboard. |
| uvicorn[standard] | `>=0.30,<1.0` | ASGI server that runs the FastAPI app (`uvicorn web_api:app`). |
| mcp[cli] | `>=1.2,<2.0` | FastMCP, used by `mcp/server.py` to expose pipeline results as MCP tools and a resource. |
| pytest | `>=8.0,<9.0` | Test runner for `tests/`. |
| pytest-cov | `>=5.0,<7.0` | Coverage measurement, enforced by the coverage gate. |
| reportlab | `>=4.0,<5.0` | Renders `docs/presentation.md` to PDF via `scripts/make_presentation_pdf.py`; not imported by the pipeline itself. |

## The four-agent build chain and the coverage gate

This project was produced by four sequential, domain-blind agents defined in `.claude/agents/`, each
reading only files the previous one wrote:

| Stage | Agent | Reads | Writes |
|---|---|---|---|
| 1 | `spec-writer` | brief, template, `AGENTS.md` | `specification.md` |
| 2 | `implementer` | `specification.md`, `AGENTS.md` | source, `research-notes.md` |
| 3 | `test-engineer` | `specification.md`, source | `tests/` |
| 4 | `doc-writer` (this agent) | `specification.md`, source, coverage | `README.md`, `HOWTORUN.md`, presentation |

No agent definition mentions transactions, fraud, or currencies — that domain knowledge lives entirely
in `specification.md` and `AGENTS.md`, so the same chain can build something unrelated from a
different brief. Handoff between stages is by file only: an agent runs in an isolated context and sees
nothing of a previous agent's reasoning, so any decision that matters was written down.

### Skills are slash commands, not `.claude/skills/`

The four workflow skills live in **`.claude/commands/`** — `write-spec.md`, `build-from-spec.md`,
`run-pipeline.md`, `validate-transactions.md` — invoked as `/write-spec`, `/run-pipeline`, and so on.

Claude Code has two features that can both be invoked with a leading slash: **slash commands**
(`.claude/commands/<name>.md`) and **Agent Skills** (`.claude/skills/<name>/SKILL.md`, which the model
can also trigger on its own from the description). This project uses slash commands, deliberately:

- **The assignment specifies the path.** `TASKS.md` uses "skill" and "slash command" interchangeably and
  names `.../commands/` every time it gives a location — for example, *"**Skill**: A slash command that
  produces a specification following the given template (e.g. `.../commands/write-spec.md`)"*, and the
  deliverables checklist lists `.../commands/run-pipeline.md` and `.../commands/validate-transactions.md`
  as the graded artifacts.
- **Both were tried; keeping both was worse.** Mirroring the four commands as `SKILL.md` files put two
  entries with identical names into the same `/` menu, with no clear precedence between them — ambiguity
  for no requirement that the commands did not already satisfy.
- **Auto-triggering is a liability for the destructive one.** The only capability Agent Skills add is
  firing on a description match rather than an explicit invocation. `/build-from-spec` respawns four
  subagents and regenerates the specification, the whole source tree, the tests, and the documentation.
  That should happen when someone types it, never because a sentence resembled a request for it.

The specification sets a line-coverage bar of **>= 90%** over `pipeline/`, `orchestrator.py`,
`web_api.py`, and `mcp/server.py`, with a push-blocking gate enforcing **>= 80%**. Running the suite
today (`python -m pytest -q`) reports **309 tests passing** at **94.00% total coverage**. The gate
itself lives in `scripts/coverage_gate.py`, is installed as a git `pre-push` hook by
`scripts/install_hooks.py`, and blocks a push whose measured coverage — re-run from scratch, not read
from a stale report — falls below 80%.

## Known limitation

The specification's original bulk-throughput target (10,000 records in under 60 seconds) was measured
and found unreachable without weakening the append-per-record durability guarantee: a synthetic
10,000-record run took ~96 seconds, of which ~83 seconds is ~51,000 individual `open()` calls under
real-time antivirus scanning. The target was revised in the specification to **10,000 records in under
120 seconds**, and the file-per-record architecture was kept deliberately. The 8-record sample run
remains well inside its bar, completing in well under a second (0.07-0.14 s measured across runs).
