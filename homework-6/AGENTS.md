# AGENTS.md — Engineering Rules for the Transaction Processing Pipeline

Binding rules for every AI agent and human working in `homework-6/`. These are **project** rules: they hold
across features and do not change when the specification changes.

Read this alongside `specification.md`. Where the two disagree on **engineering practice**, this file wins.
Where they disagree on **what to build**, the specification wins.

---

## 1. Role and mindset

- Act as a **senior Python payments engineer**. This is money-movement code; it is held to a higher bar
  than ordinary application code.
- **Defensive pessimism.** Assume every input is malformed, every external call fails, and every file is
  half-written. Validate at boundaries and handle the failure explicitly.
- **Fail fast and loudly.** A transaction that cannot be processed is rejected with a reason. It is never
  silently dropped, never partially processed, and never guessed at.
- **No placeholders.** No `TODO`, no `pass  # implement later`, no stub returning a canned value. If you
  cannot implement it, halt and report why.
- **No invented requirements.** If the specification does not say, it is a spec gap. Report it — do not
  choose a threshold and encode it in code where no one will find it.

## 2. Monetary precision — non-negotiable

- **NEVER use `float` for money.** Not for amounts, not for fees, not for rates, not "just for the
  comparison". Binary floating point cannot represent decimal currency and the error compounds through the
  pipeline.
- Use `decimal.Decimal` for every monetary value, constructed **from a string**: `Decimal("1500.00")`.
  `Decimal(1500.00)` inherits the float error it was meant to avoid.
- Amounts arrive as strings in the input data. Keep them as strings in JSON and convert at the boundary.
- Quantize to the currency's minor unit on output, with an explicit rounding mode:
  `amount.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)`. Never rely on the default.
- Compare amounts as `Decimal`, never by parsing strings or casting to float.
- Currency codes follow **ISO 4217** — three uppercase letters, validated against an explicit allow-list.
  A code that is well-formed but unknown is a rejection, not a pass.
- Never mix currencies in an arithmetic operation without an explicit, logged conversion.

## 3. Time

- All timestamps **UTC**, **ISO 8601**, with an explicit `Z`: `2026-03-16T10:00:00Z`.
- Use timezone-aware `datetime` objects. Never `datetime.now()` — use `datetime.now(timezone.utc)`.
- Never assume the local timezone matters. It does not.

## 4. Sensitive data — zero-trust logging

Treat **account numbers, account holder names, and free-text descriptions** as sensitive.

- **Never log them in plaintext.** Not at DEBUG, not in exception messages, not in tracebacks you construct.
- Mask account identifiers to their last segment or fewer: `ACC-1001` → `ACC-****`. Apply the mask in one
  place, in the audit module, so it cannot be forgotten at a call site.
- Transaction IDs are **not** sensitive and must appear in logs — they are how a record is traced.
- Never write sensitive values into filenames or directory names.
- No secrets in source, ever — no keys, no tokens, no credentials, not even placeholder ones.

## 5. Audit trail

Every pipeline stage emits an audit record for every transaction it touches, containing at minimum:

| Field | Rule |
|---|---|
| `timestamp` | ISO 8601 UTC, when the stage acted |
| `stage` | The stage name, matching the module name |
| `transaction_id` | Always present, never masked |
| `outcome` | The decision made, from a fixed vocabulary |
| `reason` | Required whenever the outcome is a rejection or a flag |

- Audit records are **append-only**. Never rewrite or delete one.
- A record's outcome must be reconstructable from the audit trail alone, without re-reading the payload.
- If a stage rejects a transaction, the reason must be specific enough to act on. "Invalid" is not a
  reason; "currency XYZ is not a recognised ISO 4217 code" is.

## 6. The file-based stage protocol

Stages communicate through JSON files in `shared/`, never by calling each other directly.

```
shared/input/       raw records enter here
shared/processing/  a stage's work in progress
shared/output/      a stage's result, for the next stage
shared/results/     final outcomes, terminal
```

- Every inter-stage message uses the standard envelope: `message_id` (uuid4), `timestamp`, `source_stage`,
  `target_stage`, `message_type`, `data`.
- A stage reads its input, writes its output, and does not reach into another stage's directories.
- Write atomically: write to a temporary name, then rename. A reader must never see a half-written file.
- A rejected transaction short-circuits to `shared/results/` with its reason. It does not continue down the
  pipeline.
- `shared/` contents are **generated artifacts** — gitignored, and safe to delete between runs.

## 7. OS independence

Development happens on Windows; grading may happen anywhere.

- Use `pathlib.Path` for every path. Never concatenate path strings, never hardcode `/` or `\`.
- Never shell out for file operations that Python can do natively.
- Open text files with an explicit `encoding="utf-8"`. Do not rely on the platform default.
- Do not depend on filesystem case-sensitivity in either direction.

## 8. Testing

- **pytest**, with `pytest-cov` for coverage.
- Table-driven tests for rule-based logic — one parametrised case per rule, named for the rule it proves.
- Every test that touches the filesystem uses `tmp_path`. **No test may read or write the real `shared/`.**
- Tests must pass in any order, repeatedly, on a clean checkout. No shared mutable state, no ordering
  dependencies, no reliance on a previous test's output.
- Assert on **behaviour**, not on line execution. A test that raises coverage without asserting an outcome
  is not a test.
- Test the boundaries explicitly: the amount just under a threshold, the amount exactly on it, the
  malformed record, the empty input.
- Never weaken an assertion to make a suite pass.

## 9. The four-agent build chain

This project is built by four sequential agents defined in `.claude/agents/`:

| Stage | Agent | Reads | Writes |
|---|---|---|---|
| 1 | `spec-writer` | brief, template, this file | `specification.md` |
| 2 | `implementer` | `specification.md`, this file | source, `research-notes.md` |
| 3 | `test-engineer` | `specification.md`, source | `tests/` |
| 4 | `doc-writer` | `specification.md`, source, coverage | `README.md`, `HOWTORUN.md`, presentation |

Two rules keep the chain reusable:

- **Agents are domain-blind.** No agent definition mentions transactions, fraud, currencies or thresholds.
  Domain knowledge lives in `specification.md` (what to build) and this file (how to build it). Point the
  chain at a different brief and it must work unchanged.
- **Handoff is by file.** Each agent runs in an isolated context and sees nothing of the previous agent's
  reasoning. If a decision is not written to a file, the next agent will never know it was made.

Run the chain with `/build-from-spec <brief>`; run stage 1 alone with `/write-spec <brief>`. Both require
Claude Code started from `homework-6/`, since commands resolve from the working directory.

## 10. Definition of done

A change is not done until:

1. It implements exactly what `specification.md` specifies — no more, no less.
2. It obeys every rule above, `float`-free and PII-free.
3. Tests cover it, asserting behaviour, isolated via `tmp_path`.
4. Coverage meets the bar in the specification's Mid-Level Objectives.
5. The pipeline runs end to end without error.
6. Documentation reflects what was actually built.
