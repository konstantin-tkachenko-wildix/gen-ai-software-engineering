# Implementation Plan: 001-bill-splitting-errors

## Source
Verified research: `context/bugs/001-bill-splitting-errors/research/verified-research.md`, quality level B.

---

## Changes

### Change 1: Fix `splitEvenly` rounding so shares always sum to total

- File: `src/split.ts`
- Location: `splitEvenly`, lines 10–11
- Fixes: Symptom 1 — split does not add up

- Before:
  ```ts
    const share = Math.round(totalCents / people);
    return new Array<number>(people).fill(share);
  ```
- After:
  ```ts
    const base = Math.floor(totalCents / people);
    const remainder = totalCents - base * people;
    return Array.from({ length: people }, (_, i) => base + (i < remainder ? 1 : 0));
  ```
- Rationale: `Math.round` assigns the same rounded value to every slot, so the sum can differ from the total by up to `people − 1` cents. The floor-plus-remainder algorithm allocates one extra cent to the first `remainder` slots, guaranteeing `sumShares === totalCents` for any integer total and any positive integer people count. `remainder = totalCents - Math.floor(totalCents / people) * people` is always in `[0, people)` when `people > 0`, so no slot ever receives more than one extra cent.
- Verify: `npm test`

---

### Change 2: Reject out-of-range discount in `applyDiscount`

- File: `src/discount.ts`
- Location: `applyDiscount`, lines 5–7
- Fixes: Symptom 2 — large or negative discount produces absurd totals

- Before:
  ```ts
  export function applyDiscount(amountCents: number, percentOff: number): number {
    return amountCents - Math.round(amountCents * (percentOff / 100));
  }
  ```
- After:
  ```ts
  export function applyDiscount(amountCents: number, percentOff: number): number {
    if (percentOff < 0 || percentOff > 100) {
      throw new RangeError(`discount must be between 0 and 100, got ${percentOff}`);
    }
    return amountCents - Math.round(amountCents * (percentOff / 100));
  }
  ```
- Rationale: A discount below 0% raises the bill unexpectedly; a discount above 100% produces a negative total. Both are indefensible at a till. Rejecting with a `RangeError` rather than silently clamping forces the caller to handle the error explicitly and gives the waiter a clear diagnostic. The 0–100 range is the only policy that makes physical sense for a discount.
- Verify: `npm test`

---

### Change 3: Reject negative tip in `addTip`

- File: `src/discount.ts`
- Location: `addTip`, lines 9–11
- Fixes: Symptom 2 (shared missing guard noted by verifier); also closes the symmetric gap in `addTip`

- Before:
  ```ts
  export function addTip(amountCents: number, tipPercent: number): number {
    return amountCents + Math.round(amountCents * (tipPercent / 100));
  }
  ```
- After:
  ```ts
  export function addTip(amountCents: number, tipPercent: number): number {
    if (tipPercent < 0) {
      throw new RangeError(`tip must be 0 or positive, got ${tipPercent}`);
    }
    return amountCents + Math.round(amountCents * (tipPercent / 100));
  }
  ```
- Rationale: A negative tip silently reduces the total, which is as indefensible as a negative discount. The verifier explicitly flagged this (`src/discount.ts:9-11`) and recommended the same guard policy. A tip of 0 is valid (no tip); any positive value is valid; negative is rejected.
- Verify: `npm test`

---

### Change 4: Catch validation errors in `runSplit` and return a clean CLI error

- File: `src/cli.ts`
- Location: `runSplit`, lines 38–39
- Fixes: Symptom 2 — without this, the `RangeError` from Changes 2/3 propagates as an unhandled exception instead of a clean `{ code: 1 }` response

- Before:
  ```ts
    const totalCents = computeTotalCents(subtotalCents, tipPercent, discountPercent);
    const shares = splitEvenly(totalCents, people);
  ```
- After:
  ```ts
    let totalCents: number;
    try {
      totalCents = computeTotalCents(subtotalCents, tipPercent, discountPercent);
    } catch (err) {
      return { code: 1, output: err instanceof Error ? err.message : String(err) };
    }
    const shares = splitEvenly(totalCents, people);
  ```
- Rationale: `runSplit` returns a `CliResult`; callers depend on this contract. Letting a `RangeError` escape would crash the process. The try-catch converts it to the idiomatic `{ code: 1, output: <message> }` form that the rest of the CLI uses for errors.
- Verify: `npm test`

---

### Change 5: Replace shell invocation with `fs.writeFileSync` in `exportReceipt`

- File: `src/export.ts`
- Location: `exportReceipt`, lines 1–12 (full file replacement)
- Fixes: Symptom 3 — spaces in the title cause the shell to word-split the redirect destination

- Before:
  ```ts
  /**
   * Writes a receipt to disk so it can be filed with the day's takings.
   */
  
  import { execSync } from 'node:child_process';
  import * as path from 'node:path';
  
  export function exportReceipt(title: string, body: string, outDir: string): string {
    const target = path.join(outDir, `${title}.txt`);
    execSync(`echo ${body} > ${target}`);
    return target;
  }
  ```
- After:
  ```ts
  /**
   * Writes a receipt to disk so it can be filed with the day's takings.
   */
  
  import * as fs from 'node:fs';
  import * as path from 'node:path';
  
  export function exportReceipt(title: string, body: string, outDir: string): string {
    const target = path.join(outDir, `${title}.txt`);
    fs.writeFileSync(target, body);
    return target;
  }
  ```
- Rationale: `execSync` passes the path and body as a shell command string. Any whitespace in `title` causes the shell to treat `monday` as the redirect target and `lunch.txt` as a trailing argument. Any shell metacharacter in `body` is also misinterpreted. `fs.writeFileSync` writes directly to the file system without invoking a shell, so any OS-legal path and any body content work correctly. The function's exported signature is unchanged.
- Verify: `npm test`

---

## Order of Application

1. **Change 1** (`src/split.ts`) — independent of the other changes; apply and verify first.
2. **Change 2** (`src/discount.ts` — `applyDiscount`) — independent; the guard must exist before Change 4 can catch it.
3. **Change 3** (`src/discount.ts` — `addTip`) — in the same file as Change 2; apply immediately after to keep the file consistent.
4. **Change 4** (`src/cli.ts`) — depends on Changes 2 and 3: the try-catch is only meaningful once the guards throw.
5. **Change 5** (`src/export.ts`) — independent of all other changes; can be applied in any slot after Change 1, but placing it last keeps the file count of changes per step uniform.

The suite can be run green after every step because no existing test exercises an out-of-range discount, a non-exact split, or a space-separated title.

---

## Expected Test Impact

All 17 existing tests should remain green without modification:

- `tests/split.test.ts` — both existing split cases use exact-divisible inputs (`1000 ÷ 4`, `900 ÷ 3`): `Math.floor` gives the same result as `Math.round` for these, and `remainder` is 0, so every share equals the old rounded value. The `people < 1` throw is untouched.
- `tests/discount.test.ts` — all existing cases use valid percentages (0%, 10%, 20%): the new guard for `applyDiscount` and `addTip` is not reached.
- `tests/cli.test.ts` — the split case (`20.00 ÷ 4`) divides exactly, and the admin-token guard is unrelated to these changes.
- `tests/money.test.ts` — no changes to `src/money.ts`.

No existing test expectation legitimately changes.

---

## Out of Scope

- **`src/money.ts` currency symbol** — The verifier noted the file hardcodes `$` while the bug report uses `£`. This is not one of the three reported symptoms, and `bug-context.md` explicitly forbids changing the output format.
- **`src/auth.ts`** — The admin-token check is correct and uninvolved in any symptom.
- **`src/index.ts`** — Pass-through; no change needed.
- **Clamping vs. rejection for discount** — The verifier recommended rejection (non-zero exit) over silent clamping. This plan follows that recommendation. Clamping would hide the operator's typo from the waiter; rejecting surfaces it.
- **Upper bound on tip** — The bug context mentions no symptom related to an excessive tip. A guard of `tipPercent >= 0` is added (matching the verifier's note), but no upper bound is imposed: a 200% tip is unusual but not physically absurd.
- **`src/cli.ts` flag parsing, `runExport` error handling** — The verifier confirmed no additional bugs in these areas beyond the unvalidated `discountPercent` (now addressed by Change 4).

---

## References

| File | Lines | Change |
|------|-------|--------|
| `src/split.ts` | 10–11 | Change 1 |
| `src/discount.ts` | 5–7 | Change 2 |
| `src/discount.ts` | 9–11 | Change 3 |
| `src/cli.ts` | 38–39 | Change 4 |
| `src/export.ts` | 1–12 | Change 5 |
