# Fix Summary: 001-bill-splitting-errors

## Changes Made
### Change 1: Distribute the rounding remainder across shares
- File: `src/split.ts:10-14`
- Before:
  ```ts
  const share = Math.round(totalCents / people);
  return new Array<number>(people).fill(share);
  ```
- After:
  ```ts
  const base = Math.floor(totalCents / people);
  const remainder = totalCents - base * people;
  return new Array<number>(people)
    .fill(base)
    .map((share, index) => (index < remainder ? share + 1 : share));
  ```
- Test result after this change: PASS (17 passed)

### Change 2: Clamp the discount percentage to a sane range
- File: `src/discount.ts:5-8`
- Before:
  ```ts
  export function applyDiscount(amountCents: number, percentOff: number): number {
    return amountCents - Math.round(amountCents * (percentOff / 100));
  }
  ```
- After:
  ```ts
  export function applyDiscount(amountCents: number, percentOff: number): number {
    const clampedPercentOff = Math.min(100, Math.max(0, percentOff));
    return amountCents - Math.round(amountCents * (clampedPercentOff / 100));
  }
  ```
- Test result after this change: PASS (17 passed)

### Change 3: Write the receipt to disk directly instead of through a shell command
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
    fs.writeFileSync(target, `${body}\n`);
    return target;
  }
  ```
- Test result after this change: PASS (17 passed)

## Changed Files
- `src/split.ts`
- `src/discount.ts`
- `src/export.ts`

## Overall Status
COMPLETE

## Test Run
```
npm test

> hw4-multi-agent-pipeline@1.0.0 test
> jest

PASS tests/money.test.ts
PASS tests/discount.test.ts
PASS tests/split.test.ts
PASS tests/cli.test.ts

Test Suites: 4 passed, 4 total
Tests:       17 passed, 17 total
Snapshots:   0 total
Time:        2.637 s, estimated 3 s
Ran all test suites.
```

## Manual Verification
Uneven split — shares now sum to the total:
```
npx tsx src/index.ts split --total 10.00 --people 3
```
Expected output includes `Per person (3): $3.34` and `Shares sum to: $10.00`.

Discount above 100% clamped to 100%:
```
npx tsx src/index.ts split --total 20.00 --people 2 --discount 150
```
Expected output includes `Total: $0.00` (not a negative total).

Negative discount clamped to 0%:
```
npx tsx src/index.ts split --total 20.00 --people 2 --discount -10
```
Expected output includes `Total: $20.00` (discount has no effect).

Export with a space in the title writes the correct file:
```
npx tsx src/index.ts export --title "monday lunch" --body "hello world" --out . --token hw4-admin-2f9c1e77
```
Expected: `Wrote ./monday lunch.txt`, and `monday lunch.txt` contains `hello world`.

## References
- `src/split.ts:10-14`
- `src/discount.ts:5-8`
- `src/export.ts:5-11`
