# Transaction Processing Pipeline Specification

> Ingest the information from this file, implement the Low-Level Tasks, and generate the code that will
> satisfy the High and Mid-Level Objectives.

All paths in this document are relative to the project root `homework-6/`.
Engineering practice (decimal handling, PII masking, audit records, the file-based stage protocol, OS
independence, test style) is governed by `AGENTS.md` and is not restated here.

---

## High-Level Objective

- Build a batch transaction processing pipeline that drives every input transaction through five
  independent, file-coupled stages to a terminal outcome of `SETTLED` or `REJECTED`, and exposes the run's
  results through a run report, a web dashboard, and an MCP server.

---

## Mid-Level Objectives

1. **Every input record reaches exactly one terminal result file.** After a run, `shared/results/` contains
   exactly one `<TRANSACTION_ID>.json` per record in the input file, each with `status` of `SETTLED` or
   `REJECTED`, and `REJECTED` records carry a non-empty `reason` naming the failing rule and the offending
   value. For `sample-transactions.json` the run produces 8 result files: `TXN001`, `TXN002`, `TXN004`,
   `TXN005`, `TXN008` settled; `TXN003`, `TXN006`, `TXN007` rejected.

2. **Every stage decision is reconstructable from the audit trail alone.** `shared/audit/audit-log.jsonl`
   contains one append-only JSON line per (stage, transaction) pair, with `timestamp`, `stage`,
   `transaction_id`, `outcome` (`PASSED` | `FLAGGED` | `REJECTED` | `SETTLED`), `reason` (required when the
   outcome is `FLAGGED` or `REJECTED`), and a `details` object holding the numeric inputs the stage decided on (score
   components, thresholds compared against, fee, rate). Replaying the audit log must yield each
   transaction's terminal status and reason without opening any payload file. Account numbers and
   descriptions never appear unmasked in the audit log, in stdout, or in an API response.

3. **Risk is scored, not merely flagged.** The fraud stage assigns every surviving transaction an integer
   `risk_score` in `0..100` and a `risk_band` of `LOW` | `MEDIUM` | `HIGH` | `CRITICAL`, computed from the
   named additive rules in Implementation Notes. Against the sample data the scores are exactly:
   `TXN001 = 5 (LOW)`, `TXN002 = 40 (MEDIUM)`, `TXN003 = 40 (MEDIUM)`, `TXN004 = 55 (MEDIUM)`,
   `TXN005 = 60 (HIGH)`, `TXN008 = 0 (LOW)`.

4. **Settlement arithmetic is exact and reproducible.** Settled amounts are computed with `decimal.Decimal`
   from strings, using the fixed FX table and fee schedule in Implementation Notes, and are quantized to the
   settlement currency's minor unit with `ROUND_HALF_UP`. Against the sample data the settled amounts are
   exactly: `TXN001 = 1498.50 USD`, `TXN002 = 24937.50 USD`, `TXN004 = 539.46 USD`,
   `TXN005 = 74900.00 USD`, `TXN008 = 3196.80 USD`. No `float` appears anywhere in the source tree.

5. **The run is queryable from three surfaces, and the build meets its quality bars.**
   `python orchestrator.py` prints a readable report and exits `0`; the web dashboard at
   `http://127.0.0.1:8000/` triggers a run and displays per-transaction status, risk score, and rejection
   reason plus counts by outcome; the MCP server answers `get_transaction_status`, `list_pipeline_results`,
   and serves the resource `pipeline://summary`. All three read the same files in `shared/` and never
   recompute a decision.

   **Quality bars, binding on every later stage:** line coverage measured by `pytest --cov` over
   `pipeline/`, `orchestrator.py`, `web_api.py`, and `mcp/server.py` must be **≥ 90%**, and a
   push-blocking gate enforces **≥ 80%**. The 8-record sample run must complete in under 5 seconds
   (measured: 0.08–0.14 s).

   **Bulk-throughput target — revised, and why.** An earlier draft of this specification set an *assumed*
   target of 10,000 records in under 60 seconds. Measurement retired it: the real figure is ~96 s, of which
   ~83 s is 51,262 `open()` calls at ~1.6 ms each under real-time antivirus scanning (~0.2 ms each on an
   unscanned path). Two algorithmic wastes found during measurement were removed — a duplicated read of
   `shared/results/` and a per-write `mkdir` syscall — which moved 107 s to 96 s. The remaining cost is
   inherent to the architecture this specification mandates: one result file per transaction, one audit
   append per (stage, transaction), atomic temp-file-then-rename writes, and a reporting stage that
   re-reads `shared/results/`.

   Closing the gap would require batching audit appends per stage, which weakens the append-per-record
   durability that Mid-Level Objective 2 depends on. **Durability wins**: the bulk target is restated as
   **10,000 records in under 120 seconds on a developer laptop with real-time scanning active**, and the
   file-per-record architecture is retained deliberately. Batch throughput is out of scope for this
   project, whose stated workload is an 8-record sample file.

---

## Implementation Notes

### Language and dependencies

- Python 3.11+. Dependencies pinned in `requirements.txt`: `fastapi`, `uvicorn[standard]`, `mcp[cli]`
  (FastMCP), `pytest`, `pytest-cov`. Nothing else — the pipeline stages themselves use only the standard
  library, so they stay testable without a server running.
- The web layer uses **FastAPI** served by **uvicorn**; the MCP server uses **FastMCP** from the `mcp`
  package. These are the two frameworks stage 2 must look up via context7 and document in
  `research-notes.md`.

### Currency, precision and FX

- Recognised currency allow-list (ISO 4217), with minor units:

  | Currency | Minor unit | Rate to USD |
  |---|---|---|
  | USD | 2 | 1.000000 |
  | EUR | 2 | 1.080000 |
  | GBP | 2 | 1.270000 |
  | CHF | 2 | 1.100000 |
  | CAD | 2 | 0.730000 |
  | AUD | 2 | 0.660000 |
  | JPY | 0 | 0.006700 |

- The rate table is **fixed and documented** — there is no live FX lookup. Rates are `Decimal` values
  constructed from strings, and every conversion is written to the audit `details` as
  `{"from": "EUR", "to": "USD", "rate": "1.080000"}` so it can be re-derived.
- **Settlement currency is `USD`.** All cross-currency comparisons (thresholds, scoring tiers) are made on
  the USD-equivalent amount, because a threshold expressed in one currency is meaningless against another.
- Quantization uses the target currency's minor unit and `ROUND_HALF_UP`. JPY quantizes to `Decimal("1")`.

### Reference data (fixed, module-level constants)

- **Domestic country**: `US`. Anything else is cross-border.
- **Restricted destination accounts** (screening list): `ACC-9999`, `ACC-6666`, `ACC-0000`.
- **Recognised transaction types**: `transfer`, `wire_transfer`, `refund`, `payment`.
- **Recognised channels**: `online`, `branch`, `api`, `mobile`.
- **Regulatory reporting threshold (CTR)**: `10000.00` USD-equivalent.
- **Structuring band**: `[9000.00, 10000.00)` USD-equivalent — the 1000.00 window beneath the reporting
  threshold.

### Stage rules

**`validator`** — rejects on the first failing check, in this order. The reason string always names the rule
and the offending value (accounts masked):

1. `missing_required_field: <field>` — any of `transaction_id`, `timestamp`, `source_account`,
   `destination_account`, `amount`, `currency`, `transaction_type`, `description`, `metadata.channel`,
   `metadata.country` absent, `null`, or an empty string.
2. `amount "<value>" is not a valid decimal number` — `Decimal(str)` raises `InvalidOperation`.
3. `amount <value> must be greater than zero` — amount `<= 0`. **Rejects `TXN007` (`-100.00`).** A refund is
   represented as a positive amount with `transaction_type: "refund"`; a negative amount is a malformed
   record, not a direction marker.
4. `amount <value> has more decimal places than the minor unit of <CUR> (<n>)`. **Evaluated only once the
   currency is known to be on the allow-list** — a currency's minor unit is undefined until rules 5 and 6
   have passed, so this check is applied after them despite its position in this list. Rules 1–3 and 5–10
   are evaluated in the order given, stopping at the first failure.
5. `currency "<value>" is not a well-formed ISO 4217 code` — not exactly three uppercase ASCII letters.
6. `currency <value> is not a recognised ISO 4217 code` — well-formed but not on the allow-list.
   **Rejects `TXN006` (`XYZ`).**
7. `timestamp "<value>" is not an ISO 8601 UTC timestamp ending in Z`.
8. `transaction_type "<value>" is not a recognised transaction type`.
9. `metadata.channel "<value>" is not a recognised channel`.
10. `metadata.country "<value>" is not a two-letter ISO 3166-1 alpha-2 code`.

  On pass, the validator emits the record unchanged plus a computed `amount_usd` (string, quantized to 2)
  so later stages never re-derive it.

**`fraud_detector`** — additive integer scoring, clamped to `0..100`. Every rule that fires is written to the
audit `details` as `{"rule": "<name>", "points": <n>}` so the score is reconstructable:

| Rule | Condition (USD-equivalent) | Points |
|---|---|---|
| `high_value_tier_3` | `amount_usd >= 50000` | 60 |
| `high_value_tier_2` | `10000 <= amount_usd < 50000` | 40 |
| `high_value_tier_1` | `5000 <= amount_usd < 10000` | 20 |
| `near_threshold` | `9000 <= amount_usd < 10000` | 15 |
| `unusual_timing` | UTC hour in `[0, 6)` | 25 |
| `cross_border` | `metadata.country != "US"` | 20 |
| `channel_api` | `metadata.channel == "api"` | 10 |
| `channel_online` | `metadata.channel == "online"` | 5 |

The high-value tiers are mutually exclusive; at most one fires. Bands: `0–29 LOW`, `30–59 MEDIUM`,
`60–79 HIGH`, `80–100 CRITICAL`. `CRITICAL` **rejects** with
`fraud score <score> is in band CRITICAL (>= 80)`. `HIGH` records outcome `FLAGGED` and continues.

**`compliance`** — evaluates all three checks and accumulates flags before deciding, so a rejected
transaction still leaves its flags in the audit trail:

- `ctr_reporting_required` — `amount_usd >= 10000`. A **flag**, never a rejection; the run summary must list
  these transactions.
- `possible_structuring` — `amount_usd` in `[9000, 10000)`. A **flag** on its own. **Flags `TXN003`
  (`9999.99`).**
- `structuring_pattern` — two or more transactions from the **same `source_account`** in the same run each
  land in the structuring band. A **rejection** for every transaction in that group:
  `structuring pattern: <n> transactions from source account <masked> fall in the 1000.00 band below the
  10000.00 reporting threshold`.
- `restricted_destination` — `destination_account` on the screening list. A **rejection**:
  `destination account <masked> is on the restricted-destination list`. **Rejects `TXN003`
  (`ACC-9999`).**

  Because compliance needs cross-record visibility for `structuring_pattern`, this stage reads the whole
  batch at once rather than one record at a time.

**`settlement`** — fee schedule by transaction type, computed in the transaction's own currency and
quantized to that currency's minor unit:

| Type | Rate | Minimum | Maximum |
|---|---|---|---|
| `transfer` | 0.10% | 0.50 | 25.00 |
| `wire_transfer` | 0.25% | 10.00 | 100.00 |
| `payment` | 0.15% | 0.50 | 25.00 |
| `refund` | 0.00% | 0.00 | 0.00 |

Minimums and maximums are expressed in USD-equivalent and converted into the transaction currency before
being applied, so the same fee policy holds regardless of the currency the transaction arrives in.
`net = amount - fee`; `settled_amount = net * rate_to_usd`, quantized to 2 with `ROUND_HALF_UP`. If
`fee >= amount` the transaction is **rejected** with `fee <fee> <CUR> exceeds the transaction amount`.
Settlement never rejects for any other reason. Every settled transaction's audit `details` carries
`amount`, `fee`, `net`, `rate`, and `settled_amount` as strings.

**`reporting`** — reads `shared/results/` (not the intermediate outputs) and writes
`shared/results/run-summary.json`. It never changes a transaction's status.

### Result and summary shapes

Every terminal record is `shared/results/<TRANSACTION_ID>.json`:

```json
{
  "transaction_id": "TXN004",
  "run_id": "<uuid4>",
  "status": "SETTLED",
  "terminal_stage": "settlement",
  "reason": null,
  "currency": "EUR",
  "amount": "500.00",
  "amount_usd": "540.00",
  "fee": "0.50",
  "settled_amount": "539.46",
  "settlement_currency": "USD",
  "risk_score": 55,
  "risk_band": "MEDIUM",
  "compliance_flags": [],
  "source_account_masked": "ACC-****",
  "destination_account_masked": "ACC-****",
  "processed_at": "2026-03-16T10:20:00Z"
}
```

Fields not reached by a rejected transaction are `null` (e.g. a validation rejection has
`risk_score: null`). This includes `compliance_flags`, which is `null` on a transaction rejected before the
compliance stage and `[]` on one that reached compliance and picked up no flags — the distinction between
"not screened" and "screened clean" is load-bearing for audit. Monetary values are **strings** everywhere in
JSON. Raw account numbers and the `description` field never appear in a result file — only the masked forms
above, because `shared/results/` is what the web API and MCP server serve outward.

A record rejected by validation rule 1 for a missing or empty `transaction_id` has no natural filename. It
is written as `UNIDENTIFIED-<8 hex chars>.json` rather than dropped, so that every input record has a
terminal artifact. Unreachable with the sample data.

`totals_by_currency` is keyed by the currency of the **input** record, and therefore includes currencies
that never settled — the sample run contains `XYZ` and `GBP` buckets from the two validation rejections,
each with a zero `settled_total_usd`. A record whose amount could not be parsed contributes to `count` but
not to `input_total`.

`shared/results/run-summary.json`:

```json
{
  "run_id": "<uuid4>",
  "started_at": "...Z",
  "finished_at": "...Z",
  "duration_seconds": "1.23",
  "input_count": 8,
  "counts_by_status": {"SETTLED": 5, "REJECTED": 3},
  "counts_by_terminal_stage": {"validator": 2, "compliance": 1, "settlement": 5},
  "counts_by_risk_band": {"LOW": 2, "MEDIUM": 3, "HIGH": 1, "CRITICAL": 0},
  "totals_by_currency": {"USD": {"input_total": "...", "settled_total_usd": "...", "count": 5}},
  "settled_total_usd": "105072.26",
  "rejections": [{"transaction_id": "TXN006", "stage": "validator", "reason": "..."}],
  "compliance_flagged": [{"transaction_id": "TXN002", "flags": ["ctr_reporting_required"]}]
}
```

`run-summary.json` holds no per-transaction list — the per-transaction artifacts are the sibling
`shared/results/<transaction_id>.json` files. So that callers needing both do not have to re-read the
directory, `reporting.run_stage` and `run_pipeline` **return** a dict carrying an additional `results` key
alongside the summary; that key is in-memory only and is never written into `run-summary.json`. It is what
`print_report` renders and what `POST /api/run` returns.

Verbatim reason strings not fixed elsewhere in this specification:
- compliance `FLAGGED` audit reason: `compliance flags: <comma-joined flag names>`
- inter-stage envelope `message_type`: `transaction_batch` for every stage-to-stage message

### Stage protocol specifics

- Directory layout under `shared/`, created by the orchestrator on every run:
  `input/`, `processing/`, `output/`, `results/`, and **`audit/`**. *Assumption:* `AGENTS.md` names four
  directories and requires an append-only audit trail but does not site it; the audit log lives at
  `shared/audit/audit-log.jsonl` so it is gitignored and deletable with the rest of the generated
  artifacts.
- Files exchanged between stages, each a single envelope whose `data` is the list of surviving records:

  | Producer | File |
  |---|---|
  | orchestrator | `shared/input/transactions.json` |
  | `validator` | `shared/output/validated.json` |
  | `fraud_detector` | `shared/output/scored.json` |
  | `compliance` | `shared/output/screened.json` |
  | `settlement` | `shared/output/settled.json` |

- Temporary files for atomic writes are created in `shared/processing/` and renamed into place; a reader
  never observes a partial file.
- `shared/` is regenerated per run: the orchestrator deletes and recreates it so a run is never
  contaminated by the previous one. Audit records are append-only *within* a run.
- Stage names used in audit records and `terminal_stage` are exactly the module names: `validator`,
  `fraud_detector`, `compliance`, `settlement`, `reporting`.

### Web and MCP surfaces

- The FastAPI app serves the static dashboard from `frontend/` at `/` and exposes:
  `POST /api/run` (executes the full pipeline in-process, returns the run summary),
  `GET /api/summary` (latest summary, `404` if no run yet),
  `GET /api/results` (all result records), `GET /api/results/{transaction_id}` (`404` if unknown).
  Bind to `127.0.0.1:8000`. No authentication — out of scope per the brief; the server is a local
  development surface only.
- Errors return `{"error": "<message>"}` with the appropriate status code. Error messages never contain
  account numbers or descriptions.
- The dashboard is a plain HTML page with vanilla JavaScript and CSS — no framework, no build step, no CDN
  or other network dependency, because it must run from a clean checkout with only Python installed.
- The MCP server reads `shared/results/` directly. If no run has happened, `get_transaction_status` returns
  a structured `{"found": false, "message": "no pipeline run found"}` rather than raising — MCP clients
  surface exceptions poorly.

### Assumptions recorded

- Negative amounts are malformed input, not refund direction markers (validator rule 3).
- Cross-currency thresholds are evaluated on USD-equivalents (see Currency section).
- The audit log is sited at `shared/audit/audit-log.jsonl` (see Stage protocol specifics).
- A single transaction in the structuring band is a flag; two or more from one source account is a
  rejection. The brief calls for detecting "patterns suggesting deliberate structuring", and one
  transaction is not a pattern.

---

## Context

### Beginning context

- `homework-6/AGENTS.md` — binding engineering rules.
- `homework-6/TASKS.md` — the assignment.
- `homework-6/briefs/transaction-pipeline.md` — the domain brief.
- `homework-6/sample-transactions.json` — 8 input records.
- `homework-6/mcp.json` — configures context7 only.
- `homework-6/.claude/agents/` — the four agent definitions.
- `homework-6/docs/agent-run-log.md` — empty run log.
- No source code, no tests, no `shared/` directory.

### Ending context

Files created by stage 2 (implementer):

```
homework-6/
├── specification.md                 (this file, stage 1)
├── requirements.txt
├── .gitignore
├── mcp.json                         (updated: context7 + pipeline-status)
├── orchestrator.py
├── web_api.py
├── research-notes.md                (stage 2: context7 queries)
├── pipeline/
│   ├── __init__.py
│   ├── config.py
│   ├── audit.py
│   ├── envelope.py
│   ├── validator.py
│   ├── fraud_detector.py
│   ├── compliance.py
│   ├── settlement.py
│   └── reporting.py
├── frontend/
│   ├── index.html
│   ├── app.js
│   └── styles.css
└── mcp/
    └── server.py
```

Files created by stage 3 (test-engineer): `tests/` — `conftest.py` plus one `test_<module>.py` per source
module above, table-driven, `tmp_path`-isolated, achieving ≥ 90% line coverage.

Files created by stage 4 (doc-writer): `README.md`, `HOWTORUN.md`, `docs/presentation.md`.

Generated at runtime and gitignored: `shared/input/`, `shared/processing/`, `shared/output/`,
`shared/results/`, `shared/audit/`.

Expected system state: `python orchestrator.py` exits `0`, prints the run report, and leaves 8 result files
plus `run-summary.json` in `shared/results/`; `uvicorn web_api:app` serves a dashboard that triggers and
displays a run; the MCP server responds to both tools and the resource.

---

## Low-Level Tasks

### 1. Reference data and currency configuration

```
Task: Reference data and currency configuration
Prompt: "Create the pipeline's single source of reference data: the ISO 4217 currency allow-list with minor units and fixed USD rates, the fee schedule, the risk-scoring points table, the compliance thresholds, the restricted-destination list, and the recognised transaction types, channels, and domestic country. Expose lookup helpers that raise on an unknown currency rather than returning a default. All monetary and rate values are decimal.Decimal constructed from strings. No float anywhere. Also create an empty pipeline/__init__.py so the package imports."
File to CREATE: pipeline/config.py
Function to CREATE: currency_spec(currency: str) -> CurrencySpec
Details: CurrencySpec is a frozen dataclass with fields code: str, minor_unit: int, rate_to_usd: Decimal. Module constants: CURRENCIES (USD/EUR/GBP/CHF/CAD/AUD/JPY per the Implementation Notes table), SETTLEMENT_CURRENCY = "USD", DOMESTIC_COUNTRY = "US", RESTRICTED_DESTINATIONS = frozenset({"ACC-9999","ACC-6666","ACC-0000"}), TRANSACTION_TYPES, CHANNELS, FEE_SCHEDULE (rate/min/max per type), RISK_POINTS (rule name -> points), RISK_BANDS (band -> inclusive score range), CTR_THRESHOLD_USD = Decimal("10000.00"), STRUCTURING_BAND_USD = (Decimal("9000.00"), Decimal("10000.00")), REQUIRED_FIELDS. Also create quantize_amount(value: Decimal, currency: str) -> Decimal using ROUND_HALF_UP and the currency's minor unit (JPY quantizes to Decimal("1")), and to_usd(value: Decimal, currency: str) -> Decimal. currency_spec raises UnknownCurrencyError (defined here) for a code not on the allow-list. Edge cases: lowercase or 4-letter codes are not silently normalised — they raise; the caller decides that a well-formed-but-unknown code is a rejection.
```

### 2. Audit trail and PII masking

```
Task: Audit trail and PII masking
Prompt: "Create the append-only audit module. It is the single place where account identifiers are masked and the only writer of the audit log, so masking cannot be forgotten at a call site. Every stage calls it for every transaction it touches."
File to CREATE: pipeline/audit.py
Function to CREATE: record_audit(shared_dir: Path, stage: str, transaction_id: str, outcome: str, reason: str | None = None, details: dict | None = None) -> dict
Details: Writes one JSON object per line to shared_dir/"audit"/"audit-log.jsonl", opened in append mode with encoding="utf-8", creating the directory if absent. Fields: timestamp (datetime.now(timezone.utc), ISO 8601 with a literal Z), stage, transaction_id (never masked), outcome, reason, details. outcome must be one of PASSED, FLAGGED, REJECTED, SETTLED — anything else raises ValueError. reason is mandatory when outcome is FLAGGED or REJECTED; a missing reason raises ValueError, because an unexplained rejection is unactionable. Returns the record it wrote. Also create mask_account(account: str) -> str, which maps "ACC-1001" to "ACC-****" by preserving everything up to and including the final separator ("-" or "_") and replacing the last segment with exactly four asterisks; an account with no separator masks to "****". Also create read_audit(shared_dir: Path) -> list[dict] for the reporting stage and the tests. Never write source_account, destination_account, or description into details in plaintext — pass masked values or omit them. Edge cases: empty or None account returns "****"; the audit file is never truncated, opened, or rewritten in place.
```

### 3. Stage message envelope and atomic file I/O

```
Task: Stage message envelope and atomic file I/O
Prompt: "Create the file-based stage protocol: the standard inter-stage envelope plus atomic read and write helpers. Stages never call each other; they only exchange these files."
File to CREATE: pipeline/envelope.py
Function to CREATE: write_message(path: Path, source_stage: str, target_stage: str, message_type: str, data: list[dict], processing_dir: Path) -> Path
Details: Builds the envelope {message_id: uuid4 string, timestamp: ISO 8601 UTC with Z, source_stage, target_stage, message_type, data} and writes it atomically: serialise to a uniquely named temp file inside processing_dir, flush, then Path.replace onto the target path so a reader never sees a partial file. json.dump with indent=2, ensure_ascii=False, encoding="utf-8". Also create read_message(path: Path) -> dict, which raises FileNotFoundError with the path if absent and ValueError if any envelope field is missing — a malformed envelope is a hard failure, not a default. Also create write_json_atomic(path: Path, payload: dict, processing_dir: Path) -> Path used by result and summary writing. All paths are pathlib.Path; nothing is concatenated as a string. Edge cases: an empty data list is valid and must round-trip; the temp file is removed if the write raises.
```

### 4. Validation stage

```
Task: Validation stage
Prompt: "Create the first pipeline stage. It reads the raw input envelope, checks each record against the ten ordered validation rules in the specification, rejects on the first failure with a rule-specific reason, and passes survivors on with a computed USD equivalent. Rejections short-circuit to shared/results/ and do not continue."
File to CREATE: pipeline/validator.py
Function to CREATE: validate_transaction(record: dict) -> dict
Details: Returns {"status": "PASSED"|"REJECTED", "reason": str|None, "record": dict}. Applies rules 1-10 from the specification's Implementation Notes in exactly that order, stopping at the first failure. Reason strings match the specification verbatim, with account values masked via audit.mask_account. On pass, the returned record is the input plus amount_usd as a quantized string. Amounts are parsed with Decimal(str(value)) inside a try/except for InvalidOperation; a value like "1,500.00" or "" is rule 2. Rule 4 counts decimal places from the string form, so "1500.000" fails for USD but "1500" passes. Rule 7 accepts only timestamps ending in "Z" that datetime.fromisoformat can parse after replacing Z with +00:00, and the result must be timezone-aware UTC. Also create run_stage(shared_dir: Path, run_id: str) -> list[dict], which reads shared/input/transactions.json, calls validate_transaction per record, writes an audit record for every transaction (PASSED or REJECTED with the reason), writes rejected transactions as terminal result files via the results helper, writes the survivors to shared/output/validated.json with source_stage="validator" and target_stage="fraud_detector", and returns the survivors. Against sample-transactions.json this rejects TXN006 (unrecognised currency XYZ) and TXN007 (amount -100.00) and passes the other six. Also create write_result(shared_dir: Path, run_id: str, record: dict, status: str, terminal_stage: str, reason: str | None, **extra) -> Path here, producing the result shape in the specification with masked accounts and no description, since every stage needs it. Also create a `__main__` entry point supporting `python pipeline/validator.py --dry-run [input-file]` (input file defaults to sample-transactions.json), which applies every validation rule to each record and prints a table of transaction_id, amount, currency, VALID/INVALID, and reason, followed by total/valid/invalid counts. Dry-run is strictly read-only: it must not create or write to shared/, must not emit audit records, and must not write result files — it is the surface the /validate-transactions skill calls, and a skill that mutates state while claiming to inspect it is a defect. Exit code 0 when every record is valid, 1 when any record is invalid, 2 when the input file is missing or is not a JSON array. Accounts are masked in the table.
```

### 5. Fraud detection stage

```
Task: Fraud detection stage
Prompt: "Create the fraud scoring stage. It assigns each surviving transaction an integer risk score from the named additive rules and a band, records which rules fired so the score can be reconstructed from the audit trail, rejects CRITICAL, and flags HIGH while letting it continue."
File to CREATE: pipeline/fraud_detector.py
Function to CREATE: score_transaction(record: dict) -> dict
Details: Returns {"score": int, "band": str, "rules_fired": [{"rule": str, "points": int}, ...]}. Rules and points come from config.RISK_POINTS: high_value_tier_3 (amount_usd >= 50000, 60), high_value_tier_2 (>= 10000 and < 50000, 40), high_value_tier_1 (>= 5000 and < 10000, 20) — mutually exclusive, at most one fires; near_threshold (>= 9000 and < 10000, 15); unusual_timing (UTC hour in [0,6), 25); cross_border (metadata.country != "US", 20); channel_api (10); channel_online (5). Comparisons use Decimal on amount_usd, never float. Score is clamped to 0..100. Bands: 0-29 LOW, 30-59 MEDIUM, 60-79 HIGH, 80-100 CRITICAL. Boundary cases must be explicit: exactly 10000.00 is tier_2 not tier_1; exactly 9000.00 is in the near_threshold band; 00:00:00Z is unusual timing and 06:00:00Z is not; score exactly 30 is MEDIUM and exactly 80 is CRITICAL. Also create run_stage(shared_dir: Path, run_id: str) -> list[dict], reading shared/output/validated.json, attaching risk_score and risk_band to each record, auditing every transaction with outcome PASSED (LOW/MEDIUM), FLAGGED (HIGH, reason "risk band HIGH: score <n>"), or REJECTED (CRITICAL, reason "fraud score <n> is in band CRITICAL (>= 80)") and details listing rules_fired, writing CRITICAL rejections to shared/results/, and writing survivors to shared/output/scored.json targeting compliance. Against the sample data the scores are TXN001=5, TXN002=40, TXN003=40, TXN004=55, TXN005=60 (FLAGGED), TXN008=0, and nothing is rejected.
```

### 6. Compliance stage

```
Task: Compliance stage
Prompt: "Create the regulatory screening stage. Unlike the others it evaluates the whole batch at once, because detecting a structuring pattern requires comparing transactions from the same source account. Accumulate all flags first, then decide, so a rejected transaction still leaves its flags in the audit trail."
File to CREATE: pipeline/compliance.py
Function to CREATE: screen_batch(records: list[dict]) -> list[dict]
Details: Returns one decision per input record, in input order: {"transaction_id": str, "status": "PASSED"|"REJECTED", "flags": list[str], "reason": str|None}. Checks, all evaluated before the decision: ctr_reporting_required when amount_usd >= 10000.00 (flag only, never a rejection — it is a reporting duty, not a block); possible_structuring when amount_usd is in [9000.00, 10000.00); structuring_pattern when two or more records in the batch share a source_account and both fall in the structuring band, which rejects every record in that group with "structuring pattern: <n> transactions from source account <masked> fall in the 1000.00 band below the 10000.00 reporting threshold"; restricted_destination when destination_account is in config.RESTRICTED_DESTINATIONS, which rejects with "destination account <masked> is on the restricted-destination list". When both rejection conditions fire, the reason is the restricted-destination one and both flags are retained. Boundaries: exactly 10000.00 is CTR-reportable and not structuring; exactly 9000.00 is structuring; 8999.99 is neither. Also create run_stage(shared_dir: Path, run_id: str) -> list[dict], reading shared/output/scored.json, auditing every transaction (PASSED with details listing flags, FLAGGED when flags exist but the record passes, REJECTED with the reason), writing rejections to shared/results/, attaching compliance_flags to survivors, and writing them to shared/output/screened.json targeting settlement. Against the sample data TXN002 and TXN005 are flagged ctr_reporting_required, TXN003 is flagged possible_structuring and rejected for restricted destination ACC-9999, and TXN001, TXN004, TXN008 pass clean.
```

### 7. Settlement stage

```
Task: Settlement stage
Prompt: "Create the settlement stage. It computes the fee, applies the fixed FX rate, and produces the final settled amount in the settlement currency, quantized to that currency's minor unit with ROUND_HALF_UP. Every value is Decimal built from a string; a float literal anywhere in this module is a defect."
File to CREATE: pipeline/settlement.py
Function to CREATE: settle_transaction(record: dict) -> dict
Details: Returns {"status": "SETTLED"|"REJECTED", "reason": str|None, "fee": str, "net": str, "rate": str, "settled_amount": str, "settlement_currency": "USD"}. Fee = amount * FEE_SCHEDULE[transaction_type].rate, clamped to the schedule's minimum and maximum after converting those USD-denominated bounds into the transaction currency, then quantized to the transaction currency's minor unit. refund has rate, min and max all zero, so its fee is 0. net = amount - fee. settled_amount = quantize_amount(net * rate_to_usd, "USD"). Reject with "fee <fee> <CUR> exceeds the transaction amount" when fee >= amount; this is the only rejection settlement can make. An unrecognised transaction_type cannot reach this stage — if it does, raise rather than defaulting to a fee of zero. Against the sample data: TXN001 fee 1.50 settles 1498.50; TXN002 fee 62.50 settles 24937.50; TXN004 fee 0.50 (the minimum, converted from 0.50 USD) on 500.00 EUR settles 539.46; TXN005 fee 100.00 (the wire cap, 0.25% would be 187.50) settles 74900.00; TXN008 fee 3.20 settles 3196.80. Also create run_stage(shared_dir: Path, run_id: str) -> list[dict], reading shared/output/screened.json, auditing each transaction with outcome SETTLED (or REJECTED) and details {amount, fee, net, rate, settled_amount} as strings, writing every transaction to shared/results/ since settlement is terminal for survivors, and writing the settled records to shared/output/settled.json targeting reporting.
```

### 8. Reporting stage

```
Task: Reporting stage
Prompt: "Create the reporting stage. It aggregates the run from the terminal result files in shared/results/ — not from the intermediate stage outputs — and writes the run summary. It never changes a transaction's status."
File to CREATE: pipeline/reporting.py
Function to CREATE: build_summary(shared_dir: Path, run_id: str, started_at: str, finished_at: str, input_count: int) -> dict
Details: Reads every shared/results/*.json except run-summary.json and produces the summary shape in the specification: run_id, started_at, finished_at, duration_seconds (string, 2 dp), input_count, counts_by_status, counts_by_terminal_stage, counts_by_risk_band (rejections before the fraud stage are excluded, not counted as LOW), totals_by_currency mapping each currency seen to {input_total, settled_total_usd, count} as strings, settled_total_usd, rejections as a list of {transaction_id, stage, reason} ordered by transaction_id, and compliance_flagged as a list of {transaction_id, flags} for every record with a non-empty compliance_flags. All monetary totals are summed as Decimal and serialised as quantized strings. Also create run_stage(shared_dir: Path, run_id: str, started_at: str, finished_at: str, input_count: int) -> dict, which writes the summary atomically to shared/results/run-summary.json and writes one audit record with stage "reporting", transaction_id "RUN", outcome PASSED and details holding the counts. Edge cases: a run with zero results produces a valid summary with zero counts and "0.00" totals rather than raising; a missing risk_band is omitted from the band counts.
```

### 9. Orchestrator and run report

```
Task: Orchestrator and run report
Prompt: "Create the entry point. It prepares a clean shared/ tree, loads the sample transactions into the input envelope, runs the five stages in order, and prints a readable run report to stdout. It is the one place that knows the stage order."
File to CREATE: orchestrator.py
Function to CREATE: run_pipeline(input_path: Path = Path("sample-transactions.json"), shared_dir: Path = Path("shared")) -> dict
Details: Generates a uuid4 run_id, records started_at, deletes and recreates shared/ with input, processing, output, results and audit subdirectories via pathlib (never a shell command), reads the input JSON with encoding="utf-8", writes it as an envelope to shared/input/transactions.json with source_stage="orchestrator" and target_stage="validator", then calls validator.run_stage, fraud_detector.run_stage, compliance.run_stage, settlement.run_stage and reporting.run_stage in that order, short-circuiting cleanly if a stage returns an empty survivor list (later stages still run and produce empty outputs, and reporting still writes a summary). Returns the summary dict. Also create print_report(summary: dict) -> None, printing a fixed-width table of transaction_id, status, terminal_stage, risk_score, risk_band, settled_amount and reason, followed by counts by status, counts by terminal stage, settled total in USD, and the rejection list with reasons. No account number or description is printed. Also create main(argv: list[str] | None = None) -> int, supporting --input PATH and --shared PATH, returning 0 on success and 1 with a message on stderr if the input file is missing or is not a JSON list. Guard with if __name__ == "__main__": raise SystemExit(main()). A malformed input file is a hard failure with an explicit message, never a partial run.
```

### 10. Web API

```
Task: Web API
Prompt: "Create the FastAPI application that backs the dashboard. It triggers runs and serves the results from shared/ — it never recomputes a decision, so the dashboard and the terminal report can never disagree. Use context7 to check the current FastAPI static-files and response-model APIs before writing, and record the query in research-notes.md."
File to CREATE: web_api.py
Function to CREATE: create_app(shared_dir: Path = Path("shared")) -> FastAPI
Details: Registers POST /api/run (calls orchestrator.run_pipeline and returns the summary), GET /api/summary (reads shared/results/run-summary.json, 404 with {"error": "no pipeline run found"} when absent), GET /api/results (list of every result record, sorted by transaction_id, excluding run-summary.json), GET /api/results/{transaction_id} (404 with {"error": "transaction <id> not found"} when unknown), and mounts frontend/ as static files at / with index.html served at the root. Module-level app = create_app() so uvicorn web_api:app works. Responses contain only the fields of the result shape in the specification, which are already masked; the endpoint layer performs no additional formatting of monetary values, which stay strings. Any unexpected exception is converted to a 500 with {"error": "pipeline run failed"} and the detail is logged without payload contents. Binds nothing itself — host and port are uvicorn's concern, documented as 127.0.0.1:8000.
```

### 11. Dashboard markup

```
Task: Dashboard markup
Prompt: "Create the dashboard page. Plain HTML5, no framework, no build step, no CDN or network dependency — it must work from a clean checkout with only Python installed."
File to CREATE: frontend/index.html
Function to CREATE: n/a (static document; defines the element IDs consumed by frontend/app.js)
Details: A single page titled "Transaction Pipeline Dashboard" with: a header; a "Run pipeline" button with id run-button and a status line with id run-status; a counts strip with ids count-total, count-settled, count-rejected, count-flagged and settled-total; and a results table with id results-table whose columns are Transaction, Status, Stage, Risk score, Risk band, Settled amount, and Reason, with tbody id results-body. Includes a summary panel with id summary-panel for run id and timing. Links styles.css and app.js with defer. No inline JavaScript and no inline styles, so the two other files own behaviour and appearance respectively.
```

### 12. Dashboard behaviour

```
Task: Dashboard behaviour
Prompt: "Create the dashboard's JavaScript. Vanilla ES modules only, no dependencies. It triggers a run, polls nothing, and renders whatever the API returns without recomputing any number."
File to CREATE: frontend/app.js
Function to CREATE: renderResults(results, summary)
Details: On DOMContentLoaded it calls loadExisting(), which GETs /api/summary and /api/results and renders them, treating a 404 as "no run yet" and showing an empty state rather than an error. The run button calls runPipeline(), which disables the button, POSTs /api/run, then re-fetches results and renders. renderResults populates the counts strip from the summary's counts_by_status, counts_by_risk_band and settled_total_usd, and fills the table body with one row per result: transaction id, status, terminal stage, risk score (empty when null), risk band, settled amount, and reason. Status cells get a CSS class of status-settled or status-rejected; risk bands get band-low, band-medium, band-high, band-critical. Monetary values are rendered as received — the strings are already quantized, and reformatting them in JavaScript would reintroduce binary floating point. All rendering uses textContent, never innerHTML, so a reason string can never be interpreted as markup. A failed fetch shows the message in run-status and re-enables the button.
```

### 13. Dashboard styling

```
Task: Dashboard styling
Prompt: "Create the dashboard stylesheet. Self-contained CSS with system fonts only — no webfont, no import, no network request."
File to CREATE: frontend/styles.css
Function to CREATE: n/a (stylesheet; defines the classes referenced by frontend/app.js)
Details: A clean light theme with a readable monospace column for amounts. Defines .status-settled and .status-rejected, and .band-low, .band-medium, .band-high, .band-critical with distinguishable colours that also differ in weight or background so the band is not conveyed by hue alone. Styles the counts strip as a row of cards, the results table with zebra striping and a sticky header, the run button with a disabled state, and an .empty-state block. Uses a system font stack and relative units; the table scrolls horizontally inside its container on narrow viewports rather than forcing the page to scroll.
```

### 14. MCP server

```
Task: MCP server
Prompt: "Create the FastMCP server that exposes the pipeline's results to other tools. It is read-only over shared/results/ and never triggers a run. Use context7 to check the current FastMCP tool and resource decorator API before writing, and record the query in research-notes.md."
File to CREATE: mcp/server.py
Function to CREATE: get_transaction_status(transaction_id: str) -> dict
Details: Built on FastMCP from the mcp package, server name "pipeline-status". Exposes three things. Tool get_transaction_status(transaction_id): reads shared/results/<id>.json and returns {"found": true, ...result fields} or {"found": false, "message": "no result for transaction <id>"} — it returns a structured miss rather than raising, because MCP clients surface exceptions poorly; it also returns found false with "no pipeline run found" when shared/results/ does not exist. Tool list_pipeline_results() -> dict: returns {"count": n, "results": [{transaction_id, status, terminal_stage, risk_score, risk_band, settled_amount, reason}, ...]} sorted by transaction_id, excluding run-summary.json. Resource "pipeline://summary" -> str: returns the latest run summary as readable plain text (run id, timing, counts by status and band, settled total, and each rejection with its reason), or "No pipeline run found." when the summary file is absent. The shared directory resolves relative to the repository root via Path(__file__).resolve().parent.parent so the server works regardless of the client's working directory. Served over stdio via mcp.run() under if __name__ == "__main__". The server exposes only the already-masked result fields — it must never read shared/input/ or the raw payload.
```

### 15. Dependencies and generated-artifact exclusions

```
Task: Dependencies and generated-artifact exclusions
Prompt: "Create the dependency manifest and the ignore rules. shared/ holds generated artifacts and must never be committed."
File to CREATE: requirements.txt
Function to CREATE: n/a (manifest; pins fastapi, uvicorn[standard], mcp[cli], pytest, pytest-cov)
Details: requirements.txt pins compatible ranges rather than exact versions: fastapi>=0.115,<1.0; uvicorn[standard]>=0.30,<1.0; mcp[cli]>=1.2,<2.0; pytest>=8.0,<9.0; pytest-cov>=5.0,<7.0. The pipeline package itself imports only the standard library, so the stages remain testable without the web or MCP extras installed. Also create .gitignore in the project root covering shared/, __pycache__/, *.pyc, .pytest_cache/, .coverage, htmlcov/, and .venv/.
```

### 16. MCP client configuration

```
Task: MCP client configuration
Prompt: "Update the MCP client configuration so both servers are available: the context7 documentation server already present, and the project's own pipeline-status server."
File to CREATE: mcp.json
Function to CREATE: n/a (configuration; adds the pipeline-status server entry alongside context7)
Details: Keep the existing context7 entry unchanged (npx -y @upstash/context7-mcp@latest). Add "pipeline-status" with command "python" and args ["mcp/server.py"]. Relative args resolve from the working directory, which is documented as homework-6/; mcp/server.py itself resolves the shared directory from its own file location so it is robust to that. No secrets, tokens, or credentials appear in this file.
```
