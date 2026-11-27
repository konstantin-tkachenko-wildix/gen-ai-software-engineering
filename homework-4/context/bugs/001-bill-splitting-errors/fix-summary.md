# Fix Summary: 001-bill-splitting-errors

## Changes Made

### Change 1: Fix `splitEvenly` rounding so shares always sum to total
- File: `src/split.ts:10-11`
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
- Test result after this change: PASS (17 passed)

### Change 2: Reject out-of-range discount in `applyDiscount`
- File: `src/discount.ts:5-7`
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
- Test result after this change: PASS (17 passed)

### Change 3: Reject negative tip in `addTip`
- File: `src/discount.ts:9-11`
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
- Test result after this change: PASS (17 passed)

### Change 4: Catch validation errors in `runSplit` and return a clean CLI error
- File: `src/cli.ts:38-39`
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
- Test result after this change: PASS (17 passed)

### Change 5: Replace shell invocation with `fs.writeFileSync` in `exportReceipt`
- File: `src/export.ts:1-12`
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
- Test result after this change: PASS (17 passed)

## Changed Files
- `src/split.ts`
- `src/discount.ts`
- `src/cli.ts`
- `src/export.ts`

## Overall Status
COMPLETE

## Test Run
```
npm test

> hw4-multi-agent-pipeline@1.0.0 test
> jest

PASS tests/money.test.ts
PASS tests/split.test.ts
PASS tests/discount.test.ts
PASS tests/cli.test.ts

Test Suites: 4 passed, 4 total
Tests:       17 passed, 17 total
Snapshots:   0 total
Time:        2.736 s
Ran all test suites.
```

## Manual Verification

### Change 1: Split rounding
```bash
npx tsx src/index.ts split --total 10.00 --people 3
```
Expected output should show three equal or nearly equal shares that sum to $10.00 (1000 cents).

### Change 2: Discount validation
```bash
npx tsx src/index.ts split --total 10.00 --people 2 --discount 150
```
Expected: Error message "discount must be between 0 and 100, got 150" with exit code 1.

### Change 3: Tip validation
```bash
npx tsx src/index.ts split --total 10.00 --people 2 --tip -5
```
Expected: Error message "tip must be 0 or positive, got -5" with exit code 1.

### Change 4: CLI error handling
Both validation errors above now produce clean CLI errors rather than unhandled exceptions.

### Change 5: Export with spaces in title
```bash
npx tsx src/index.ts export --title "monday lunch" --body "Receipt" --out /tmp --token admin
```
Expected: File written successfully to `/tmp/monday lunch.txt` (without shell word-splitting the filename).

## References
- `src/split.ts:10-11` — Change 1
- `src/discount.ts:5-7` — Change 2
- `src/discount.ts:9-11` — Change 3
- `src/cli.ts:38-39` — Change 4
- `src/export.ts:1-12` — Change 5
