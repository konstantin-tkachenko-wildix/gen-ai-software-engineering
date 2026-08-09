---
description: Validate transactions without running the full pipeline
argument-hint: [input-file]
allowed-tools: Bash, Read, Glob
---

Validate all transactions without processing them. Read-only: no stage runs, no `shared/` directory is
created or modified, nothing is settled.

**Input:** `$1` (default: `sample-transactions.json`)

## Steps

1. **Run the validator in dry-run mode:**

   ```
   python pipeline/validator.py --dry-run [input-file]
   ```

   Dry-run applies every validation rule and reports the outcome without writing audit records, result
   files, or stage output.

2. **Report the counts:** total records, valid, invalid.

3. **Show a table** of results — one row per transaction with its id, amount, currency, `VALID` /
   `INVALID`, and the rejection reason where there is one.

4. **Group the rejection reasons** by rule, so a systematic problem in the input is visible as a pattern
   rather than as a list of individual failures.

## Notes

- Validation checks required fields, amount parseability and sign, ISO 4217 currency, timestamp format,
  transaction type, channel, and country code. Rules are applied in the order `specification.md` defines,
  stopping at the first failure — so a record can have more than one problem while reporting only the
  first. Say so when reporting, rather than implying the reason listed is the only defect.
- A record passing validation is not a record that will settle. Fraud, compliance, and settlement all run
  later and can still reject it. Do not describe validated transactions as approved.
- Account numbers appear masked in output by design.
