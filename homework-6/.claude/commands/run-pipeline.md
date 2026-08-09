---
description: Run the transaction processing pipeline end-to-end and summarise the results
allowed-tools: Bash, Read, Glob
---

Run the transaction processing pipeline end-to-end.

## Steps

1. **Check the input exists.** Confirm `sample-transactions.json` is present in the project root and is a
   non-empty JSON array. If it is missing, stop and say so — do not run the pipeline against nothing.

2. **Run the pipeline:** `python orchestrator.py`

   No manual cleanup step is needed. The orchestrator calls `prepare_shared()` on startup
   (`orchestrator.py`), which deletes `shared/` and recreates its subdirectories, so a run can never be
   contaminated by a previous one's artifacts. Do not delete `shared/` by hand first — it is redundant,
   and in a restricted environment a blocked `rm` would fail the command for no reason.

3. **Summarise the results** from `shared/results/`:
   - total input records, and how many reached a terminal state
   - counts by status (`SETTLED` / `REJECTED`) and by terminal stage
   - counts by risk band, and the settled total in the settlement currency
   - confirm every input transaction id has exactly one result file — a missing one is a silent drop and
     the most serious failure this pipeline can have

4. **Report every rejection** with its transaction id, the stage that rejected it, and the reason. Also
   list transactions that were flagged but still settled — a flag that nobody reads is a flag that does
   nothing.

5. **Report the exit code.** A non-zero exit means the run failed; show the error rather than the summary,
   and do not describe a failed run as completed.

## Notes

- Account numbers appear masked (`ACC-****`) in all output. That is correct, not a bug — do not attempt to
  unmask them, and do not read raw values out of `sample-transactions.json` to "improve" the report.
- Report the numbers the run actually produced. If a count contradicts what `specification.md` says to
  expect, that discrepancy is the finding — say so plainly instead of reporting the expected figure.
