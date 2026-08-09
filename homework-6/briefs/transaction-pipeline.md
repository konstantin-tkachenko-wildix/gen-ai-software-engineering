# Brief — Transaction Processing Pipeline

The single domain input to the build chain. Everything downstream is derived from this file via
`specification.md`. To build something else with the same four agents, write a different brief.

## What we need

A batch transaction processing pipeline for a payments back office. It ingests raw transaction records,
puts each one through a sequence of independent stages, and produces a final outcome per transaction plus a
summary of the run.

Every transaction reaches a terminal state — settled or rejected — and every decision along the way is
traceable afterwards from the audit trail alone.

## Input data

`sample-transactions.json` — 8 records. Read it before specifying anything; its shape and its deliberate
edge cases should drive the rules.

Each record carries: `transaction_id`, `timestamp` (ISO 8601 UTC), `source_account`, `destination_account`,
`amount` (a **string**, to preserve decimal precision), `currency`, `transaction_type`, `description`, and
`metadata` with `channel` and `country`.

The sample deliberately includes an unrecognised currency code, a negative amount, two high-value transfers,
one amount sitting just below a round threshold, and one transaction timed in the small hours from a
non-domestic country. Each of these needs a defined outcome.

## Stages

Five, in order. Each is an independent module that reads the previous stage's output and writes its own.

1. **Validation** — required fields present, amount parseable and positive, currency a recognised ISO 4217
   code, timestamp well-formed.
2. **Fraud detection** — score each transaction for risk. High value, unusual timing, and cross-border
   movement all contribute. Produce a numeric score and a band, not just a boolean.
3. **Compliance** — regulatory screening: large-value reporting thresholds, patterns suggesting deliberate
   structuring beneath a threshold, and destination screening.
4. **Settlement** — compute the final settled amount: any applicable fee, any currency conversion, rounded
   to the currency's minor unit. Decimal arithmetic throughout.
5. **Reporting** — aggregate the run into a summary: counts by outcome, totals by currency, and the
   rejections with their reasons.

A transaction rejected at any stage goes straight to the results directory with its reason and does not
continue.

## Also required

- **An orchestrator** that prepares the working directories, loads the sample data, runs the stages in
  order, and prints a readable run report.
- **A web front-end** — a small dashboard that triggers a run and displays results: per-transaction status,
  risk score, and rejection reason, plus counts. Prefer a plain page with no build step over a framework.
- **An MCP server** exposing the pipeline's results to other tools: look up one transaction's status by id,
  list all processed results, and expose the latest run summary as a readable resource.

## Constraints

Engineering rules — decimal handling, PII masking, audit records, the file-based stage protocol, OS
independence, test style — are in `AGENTS.md` and are binding. Do not restate them in the specification;
specify what to build, and let `AGENTS.md` govern how.

Two bars the specification must state explicitly, because later stages read them from it:

- **Test coverage ≥ 90%** (a push-blocking gate enforces ≥ 80%).
- Every stage's decision must be reconstructable from the audit trail without re-reading the payload.

## Out of scope

No database — the filesystem is the store. No authentication, no real payment network, no live FX rates
(use a fixed, documented rate table). Batch processing only; no streaming or real-time ingestion.
