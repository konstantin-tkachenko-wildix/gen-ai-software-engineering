# Transaction Processing Pipeline

A batch transaction pipeline built by a four-agent chain, not by hand.

Konstantin Tkachenko

---

# The problem

- A payments back office needs every incoming transaction to reach a **terminal outcome** —
  `SETTLED` or `REJECTED` — with no silent drops.
- Every decision has to be **explainable after the fact**, from an audit trail alone, without
  re-opening the original payload.
- Money arithmetic has zero tolerance for binary floating point.
- The sample input deliberately hides landmines: an unknown currency, a negative amount, a
  near-threshold amount, structuring across two records, a restricted destination.

---

# What was built

- Five independent, file-coupled pipeline stages: `validator`, `fraud_detector`, `compliance`,
  `settlement`, `reporting`.
- An orchestrator that runs them in order and prints a report.
- A FastAPI web dashboard and a FastMCP server that both read the same files the report does.
- `AGENTS.md` binding rules: `Decimal`-only money, PII masking in one place, append-only audit,
  atomic file writes, `tmp_path`-isolated tests.

---

# Architecture: stages only talk through files

```
sample-transactions.json -> shared/input/transactions.json
        |
   validator      -> shared/output/validated.json   (rejects short-circuit to shared/results/)
        |
   fraud_detector -> shared/output/scored.json       (CRITICAL rejects; HIGH flags, continues)
        |
   compliance     -> shared/output/screened.json     (reads the whole batch at once)
        |
   settlement     -> shared/output/settled.json      (every survivor becomes terminal here)
        |
   reporting      -> shared/results/run-summary.json (reads shared/results/, not the stage outputs)
```

- Every stage also appends to `shared/audit/audit-log.jsonl` — one line per (stage, transaction).
- `shared/processing/` holds the temp file each atomic write renames into place.
- `shared/` is deleted and recreated on every run, by `orchestrator.py`, via `pathlib` — never a
  shell command.

---

# Stage 1 — validator

- Ten ordered rules; rejects on the **first** failure, reason names the rule and the offending
  (masked) value.
- Rule 4 (decimal places vs. minor unit) only applies once rules 5-6 confirm the currency is known
  — a spec gap the implementer caught and the spec was amended to fix.
- On the sample data: rejects `TXN006` (currency `XYZ`) and `TXN007` (amount `-100.00`).

---

# Stage 2 — fraud_detector

- Additive integer score, 0-100, clamped; every firing rule recorded so the score is
  reconstructable from the audit trail alone.
- High-value tiers are mutually exclusive — at most one fires.
- `CRITICAL` (80-100) rejects; `HIGH` (60-79) flags and continues.

| Transaction | Score | Band |
|---|---|---|
| TXN001 | 5 | LOW |
| TXN002 | 40 | MEDIUM |
| TXN003 | 40 | MEDIUM |
| TXN004 | 55 | MEDIUM |
| TXN005 | 60 | HIGH (flagged, continues) |
| TXN008 | 0 | LOW |

---

# Stage 3 — compliance

- The one stage that reads the **whole batch**, because detecting structuring needs cross-record
  visibility.
- Accumulates all flags before deciding, so a rejected transaction still carries its flags in the
  audit trail.
- On the sample data: `TXN002`, `TXN005` flagged `ctr_reporting_required`; `TXN003` flagged
  `possible_structuring` **and** rejected for `restricted_destination` (`ACC-9999`).

---

# Stage 4 — settlement

- Fee by transaction type, USD-denominated min/max converted into the transaction's own currency,
  quantized with `ROUND_HALF_UP`.
- `settled_amount = quantize((amount - fee) * rate_to_usd, "USD")`.
- Verified settled amounts (measured, matching the specification exactly):

| Transaction | Currency | Fee | Settled (USD) |
|---|---|---|---|
| TXN001 | USD | 1.50 | 1498.50 |
| TXN002 | USD | 62.50 | 24937.50 |
| TXN004 | EUR | 0.50 (min, converted) | 539.46 |
| TXN005 | USD | 100.00 (wire cap) | 74900.00 |
| TXN008 | USD | 3.20 | 3196.80 |

---

# Stage 5 — reporting

- Reads the **terminal** files in `shared/results/`, never the intermediate stage outputs, and
  never changes a status.
- Writes `run-summary.json`: counts by status/stage/risk-band, totals by currency, the rejection
  list, the compliance-flagged list.
- The per-transaction detail is *not* in `run-summary.json` on disk — it is returned in-memory
  alongside the summary (a documented spec amendment) so `print_report` and the API don't have to
  re-read the directory.

---

# The four-agent build chain

- **spec-writer** -> `specification.md`
- **implementer** -> source + `research-notes.md`
- **test-engineer** -> `tests/`
- **doc-writer** (this agent) -> `README.md`, `HOWTORUN.md`, this presentation

Key property: **the agents are domain-blind and reusable.** No agent definition in `.claude/agents/`
mentions transactions, fraud, or currency — that knowledge lives only in `specification.md` and
`AGENTS.md`. Point the same four agents at a different brief and they build something unrelated,
unchanged.

Handoff is **by file, not by memory** — each agent runs in an isolated context and sees nothing of a
previous agent's reasoning. Whatever wasn't written to `specification.md` or `research-notes.md`
never reaches the next stage.

---

# Demo / results (measured, not projected)

- `python orchestrator.py` — exit 0, run duration **0.07 s** on the 8-record sample (bar: < 5 s).
- 8 result files in `shared/results/`: **5 SETTLED** (`TXN001,002,004,005,008`), **3 REJECTED**
  (`TXN003,006,007`) — matches the specification's Mid-Level Objective 1 exactly.
- Settled total: **105072.26 USD**.
- `python pipeline/validator.py --dry-run` — exit 1, **6 valid / 2 invalid**, writes nothing.
- Web dashboard verified live: `GET /` -> 200, `POST /api/run` -> 200 with the summary,
  `GET /api/summary` -> 200 with the same numbers the terminal report prints.

---

# Testing and the coverage gate

- `python -m pytest -q`: **309 tests passing**, **94.00% total coverage** (spec bar: >= 90%).
- Per-file coverage measured today:

| File | Coverage |
|---|---|
| pipeline/audit.py, compliance.py, config.py, fraud_detector.py, __init__.py | 100% |
| pipeline/reporting.py | 96.30% |
| pipeline/validator.py | 95.98% |
| pipeline/settlement.py | 92.16% |
| web_api.py | 93.18% |
| orchestrator.py | 87.96% |
| mcp/server.py | 83.64% |
| pipeline/envelope.py | 82.69% |

- Table-driven tests for every rule, boundary cases explicit (9999.99 vs 10000.00, hour 00:00 vs
  06:00, JPY quantization, fee >= amount), every filesystem test isolated with `tmp_path`.
- **Push-blocking gate** (`scripts/coverage_gate.py`, installed via `scripts/install_hooks.py`):
  re-runs the full suite on `git push` and rejects the push below 80% coverage — measured fresh
  every time, never read from a stale report.

---

# MCP integration

- `mcp/server.py` — FastMCP server, name `pipeline-status`, registered in `mcp.json` alongside
  `context7`.
- Read-only over `shared/results/`; never triggers a run, never touches `shared/input/` or a raw
  payload.
- `get_transaction_status(id)` returns a structured `{"found": false, ...}` miss rather than
  raising — MCP clients surface exceptions poorly.
- `list_pipeline_results()` and the `pipeline://summary` resource were verified during
  implementation to return all 8 results and the readable summary text respectively.

---

# Divergences from the original specification draft

- Bulk-throughput target revised: an assumed **10,000 records / < 60 s** was measured at **~96 s**
  (mostly `open()` overhead under real-time antivirus scanning). Two real algorithmic wastes were
  removed first (107 s -> 96 s); the rest is inherent to the file-per-record durability guarantee.
  Target restated as **< 120 s**; durability was kept over speed.
- Validator rule ordering, `UNIDENTIFIED-<8hex>` fallback filenames, `totals_by_currency` keying,
  and the `compliance_flags: null` vs `[]` distinction were all spec gaps the implementer found and
  the specification was amended to close — see `docs/agent-run-log.md` for the full list.

---

# Lessons learned

- **Domain-blind agents force domain knowledge into files.** Every ambiguity the implementer hit
  had to become a specification amendment, not a code comment — which means the next agent, and the
  next brief, can see it too.
- **Measuring beats assuming.** The original performance target was a guess; the real number
  (~96 s, dominated by `open()` calls under AV scanning) only appeared once the bulk run was
  actually timed, and it changed what "done" meant.
- **A durability guarantee has a real cost, and it should be visible.** File-per-record writes are
  slower than batching, and the specification says so explicitly rather than hiding the trade-off.
- **A coverage gate that reads a stale report isn't a gate.** `scripts/coverage_gate.py` re-runs
  the suite from scratch on every push for exactly this reason.
