# Codebase Research: 001-bill-splitting-errors

## Symptoms Investigated

1. **Symptom 1 — the split does not add up**: a penny goes missing on bills that do not divide exactly. LOCATED.
2. **Symptom 2 — a large discount makes the total negative**: no boundary validation on the discount percentage. LOCATED.
3. **Symptom 3 — exporting a receipt with a space in the title**: shell injection / word-splitting breaks the output path. LOCATED.

---

## Findings

### Finding 1: All shares are rounded to the same value; the remainder is discarded

- Symptom: Symptom 1 — the split does not add up
- Location: `src/split.ts:10-11`
- Current code:
  ```ts
  const share = Math.round(totalCents / people);
  return new Array<number>(people).fill(share);
  ```
- Why it produces the symptom:

  `Math.round(totalCents / people)` computes a single rounded share value and then
  fills *every* slot with that same value. No adjustment is made for the remainder.

  Concrete walk-through for £10.00 (1000 cents) ÷ 3 people:
  - `1000 / 3 = 333.333…`
  - `Math.round(333.333) = 333`
  - Array returned: `[333, 333, 333]`
  - `sumShares([333, 333, 333]) = 999`  → one cent missing

  For £20.00 (2000 cents) ÷ 3 people:
  - `2000 / 3 = 666.666…`
  - `Math.round(666.666) = 667`
  - Array returned: `[667, 667, 667]`
  - `sumShares([667, 667, 667]) = 2001`  → one cent over (different rounding direction)

  For £5.00 (500 cents) ÷ 7 people:
  - `500 / 7 = 71.428…`
  - `Math.round(71.428) = 71`
  - Array returned: `[71, 71, 71, 71, 71, 71, 71]`
  - `sumShares(…) = 497`  → three cents missing

  The correct algorithm is to assign `Math.floor(total / people)` to every share and
  then add 1 cent to the first `total % people` shares. That guarantees
  `sumShares(shares) === totalCents` exactly.

- Confidence: high

---

### Finding 2: No bounds validation on the discount percentage

- Symptom: Symptom 2 — a large discount / negative discount
- Location: `src/discount.ts:5-7`
- Current code:
  ```ts
  export function applyDiscount(amountCents: number, percentOff: number): number {
    return amountCents - Math.round(amountCents * (percentOff / 100));
  }
  ```
- Why it produces the symptom:

  `percentOff` is accepted without any guard. Two failure modes:

  **Over-100% discount (e.g., 150% off a £10 bill):**
  - `discountAmount = Math.round(1000 * (150 / 100)) = Math.round(1500) = 1500`
  - `1000 - 1500 = -500`  → total is −£5.00

  Then `splitEvenly(-500, 2)` divides −500 by 2 and fills both shares with `Math.round(-250) = -250`, so each diner is "owed" £2.50 — the till hands out money.

  **Negative discount (e.g., −10% "discount"):**
  - `discountAmount = Math.round(1000 * (-10 / 100)) = Math.round(-100) = -100`
  - `1000 - (-100) = 1100`  → bill goes *up* instead of down

  Neither `computeTotalCents` (`src/discount.ts:13-20`) nor `runSplit` (`src/cli.ts:32-51`) adds any validation before calling `applyDiscount`. The value flows unchecked from the CLI flag all the way through.

  The `addTip` function at `src/discount.ts:9-11` has the same absence of validation but was not reported as a symptom; noting it here for completeness.

- Confidence: high

---

### Finding 3: `execSync` passes the file path unquoted to the shell

- Symptom: Symptom 3 — exporting a receipt with a space in the title
- Location: `src/export.ts:10`
- Current code:
  ```ts
  execSync(`echo ${body} > ${target}`);
  ```
- Why it produces the symptom:

  `target` is built correctly by `path.join` (`src/export.ts:9`):
  ```ts
  const target = path.join(outDir, `${title}.txt`);
  ```
  For `title = "monday lunch"` and `outDir = "."`, `target` is `"monday lunch.txt"`.

  However, `execSync` receives a raw shell command string:
  ```
  echo <body> > monday lunch.txt
  ```
  The shell performs word-splitting on the unquoted tokens. It interprets `monday`
  as the redirect destination and `lunch.txt` as a trailing argument to `echo`.
  Result: a file named `monday` is created (as reported on one machine), or the
  shell raises a parse error (as reported on another, depending on the shell's
  redirect-error behaviour when `lunch.txt` is a non-existent path expression).

  The `body` operand to `echo` is likewise unquoted, so any special shell
  characters (e.g. `$`, `` ` ``, `!`) in the body text would also be
  misinterpreted. This is a secondary hazard but was not explicitly reported.

  The simplest correct fix is to replace `execSync` with `fs.writeFileSync`, which
  never involves a shell and handles any path that the OS itself permits.

- Confidence: high

---

## Areas Checked and Cleared

- `src/money.ts` — `parseAmountToCents` and `formatCents` are straightforward; they
  handle the £/$ formatting correctly and are not involved in any of the three
  symptoms.
- `src/auth.ts` — admin-token check; not involved.
- `src/index.ts` — entry point; just calls `runCli` and exits. Not involved.
- `src/cli.ts` — `parseFlags`, `runSplit`, `runExport`, `runCli` — these pass data
  through to the functions above. No additional bugs here beyond passing the
  unvalidated `discountPercent` from the flag map to `computeTotalCents`.
- `tests/split.test.ts` — only tests exact-division cases (1000÷4, 900÷3), so the
  rounding bug in `splitEvenly` is never exercised.
- `tests/discount.test.ts` — tests valid percentages (0%, 10%, 20%) only; no
  boundary values.
- `tests/money.test.ts` — correct coverage for the parse/format helpers.
- `tests/cli.test.ts` — integration tests for exactly-divisible splits and the
  admin-token guard; no tests for the three reported symptoms.

---

## Open Questions

None.

---

## References

| File | Lines inspected |
|---|---|
| `src/split.ts` | 1-16 |
| `src/money.ts` | 1-18 |
| `src/discount.ts` | 1-20 |
| `src/export.ts` | 1-12 |
| `src/cli.ts` | 1-74 |
| `src/index.ts` | 1-6 |
| `src/auth.ts` | 1-12 |
| `tests/split.test.ts` | 1-21 |
| `tests/discount.test.ts` | 1-27 |
| `tests/money.test.ts` | 1-25 |
| `tests/cli.test.ts` | 1-21 |
| `context/bugs/001-bill-splitting-errors/bug-context.md` | 1-61 |
