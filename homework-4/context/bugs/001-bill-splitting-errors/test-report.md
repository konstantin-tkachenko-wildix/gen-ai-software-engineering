# Test Report: 001-bill-splitting-errors

## Scope

Generated tests cover all five changed files identified in `fix-summary.md`:
- `src/split.ts` — rounding algorithm fix
- `src/discount.ts` — discount and tip validation
- `src/cli.ts` — CLI error handling for validation errors
- `src/export.ts` — file export with fs.writeFileSync

No changes were made to `src/money.ts`, `src/auth.ts`, or `src/index.ts`, so they were not covered by new tests.

## Generated Tests

| Test file | Test | Covers | Regression for |
|---|---|---|---|
| `tests/split.test.ts` | splits a bill that does not divide evenly, summing to the total | `src/split.ts:10-12` | Change 1: shares sum to total with floor+remainder algorithm |
| `tests/split.test.ts` | distributes the remainder to the first people when dividing unevenly | `src/split.ts:10-12` | Change 1: remainder distribution correctness |
| `tests/split.test.ts` | splits with remainder of 1 cent over two people | `src/split.ts:10-12` | Change 1: minimal remainder case |
| `tests/discount.test.ts` | rejects a discount above 100% | `src/discount.ts:5-8` | Change 2: bounds check on discount |
| `tests/discount.test.ts` | rejects a negative discount | `src/discount.ts:5-8` | Change 2: negative discount rejection |
| `tests/discount.test.ts` | applies 100% discount correctly | `src/discount.ts:5-8` | Change 2: boundary case at upper bound |
| `tests/discount.test.ts` | rejects a negative tip | `src/discount.ts:12-15` | Change 3: negative tip rejection |
| `tests/discount.test.ts` | accepts zero tip | `src/discount.ts:12-15` | Change 3: boundary case at lower bound |
| `tests/discount.test.ts` | handles large tip percentages | `src/discount.ts:12-15` | Change 3: no upper bound on tip |
| `tests/cli.test.ts` | returns error code 1 when discount is out of range | `src/cli.ts:38-43` | Change 4: CLI converts RangeError to exit code 1 |
| `tests/cli.test.ts` | returns error code 1 when tip is negative | `src/cli.ts:38-43` | Change 4: CLI converts RangeError to exit code 1 |
| `tests/cli.test.ts` | splits a bill with non-evenly distributed shares | `src/cli.ts:44` | Change 1: end-to-end integration |
| `tests/export.test.ts` | writes a receipt to disk with a simple title | `src/export.ts:8-11` | Change 5: basic fs.writeFileSync functionality |
| `tests/export.test.ts` | handles titles with spaces correctly | `src/export.ts:8-11` | Change 5: spaces in filename (old code would word-split) |
| `tests/export.test.ts` | handles multiple spaces in the title | `src/export.ts:8-11` | Change 5: consecutive spaces boundary case |
| `tests/export.test.ts` | writes special characters in the body without shell interpretation | `src/export.ts:8-11` | Change 5: shell metacharacters (old execSync would interpret them) |

## FIRST Compliance

| Property | How it is satisfied |
|---|---|
| **Fast** | All tests run in milliseconds. No sleeps, no timers. File I/O in export tests uses temporary directories only, created fresh in `beforeEach` and cleaned in `afterEach`. No network calls, no database, no spawning processes. |
| **Independent** | Each test is self-contained. Temporary directories are created fresh for each export test; mutation in one test does not affect others. Split, discount, and CLI tests are pure functions with no side effects. Tests pass when run alone (verified by `npx jest tests/<file>.test.ts` for each file). |
| **Repeatable** | No `Date.now()`, `Math.random()`, or clock/timezone dependencies. All assertions use fixed literals (cents, percentages, strings). Filenames in export tests use fixed test data, not time-based values. Behavior depends only on function inputs, not environment. |
| **Self-validating** | Every test asserts exact expected values: `toEqual([334, 333, 333])`, `toBe(1000)`, `toThrow(RangeError)`, `toContain('discount must be...')`, `fs.existsSync(target)`. No console.log, no manual inspection. One test, one assertion or related set (e.g., RangeError + message). |
| **Timely** | Tests are written to cover the five changes in `fix-summary.md`. Each regression test targets the exact behavior described (split sums to total, discount rejects out-of-range, tip rejects negative, CLI converts error to exit code, export handles spaces). Boundary tests cover the edge cases mentioned in the plan (remainder = 0 vs. remainder > 0, discount = 0 vs. 100, tip = 0, large tip, spaces and special chars in export). Coverage is narrow and focused. |

## Test Run

```
npm test

> hw4-multi-agent-pipeline@1.0.0 test
> jest

PASS tests/money.test.ts
PASS tests/cli.test.ts
PASS tests/discount.test.ts
PASS tests/split.test.ts
PASS tests/export.test.ts

Test Suites: 5 passed, 5 total
Tests:       33 passed, 33 total
Snapshots:   0 total
Time:        3.174 s
Ran all test suites.
```

## Regression Evidence

### Change 1: Split Rounding

**Test**: `splits a bill that does not divide evenly, summing to the total`

**Assertion**: `sumShares(splitEvenly(1000, 3)) === 1000` and `splitEvenly(1000, 3) === [334, 333, 333]`

**Pre-fix code behavior**:
```ts
const share = Math.round(1000 / 3);  // 333
return new Array(3).fill(333);       // [333, 333, 333] — sum is 999
```

**Post-fix code behavior**:
```ts
const base = Math.floor(1000 / 3);   // 333
const remainder = 1000 - 333 * 3;    // 1
return [333 + 1, 333, 333];          // [334, 333, 333] — sum is 1000
```

### Change 2: Discount Validation

**Test**: `rejects a discount above 100%`

**Assertion**: `applyDiscount(1000, 150)` throws `RangeError` with message matching `/discount must be between 0 and 100, got 150/`

**Pre-fix code behavior**:
```ts
return 1000 - Math.round(1000 * (150 / 100));  // 1000 - 1500 = -500
```

**Post-fix code behavior**:
```ts
if (150 < 0 || 150 > 100) {
  throw new RangeError('discount must be between 0 and 100, got 150');
}
```

### Change 3: Tip Validation

**Test**: `rejects a negative tip`

**Assertion**: `addTip(1000, -5)` throws `RangeError` with message matching `/tip must be 0 or positive, got -5/`

**Pre-fix code behavior**:
```ts
return 1000 + Math.round(1000 * (-5 / 100));  // 1000 - 50 = 950
```

**Post-fix code behavior**:
```ts
if (-5 < 0) {
  throw new RangeError('tip must be 0 or positive, got -5');
}
```

### Change 4: CLI Error Handling

**Test**: `returns error code 1 when discount is out of range`

**Assertion**: `runCli(['split', '--total', '20.00', '--people', '4', '--discount', '150']).code === 1` and output contains `'discount must be between 0 and 100'`

**Pre-fix code behavior**:
```ts
const totalCents = computeTotalCents(subtotalCents, tipPercent, 150);  // Throws unhandled RangeError
```

**Post-fix code behavior**:
```ts
try {
  totalCents = computeTotalCents(subtotalCents, tipPercent, 150);
} catch (err) {
  return { code: 1, output: 'discount must be between 0 and 100, got 150' };
}
```

### Change 5: Export with Spaces

**Test**: `handles titles with spaces correctly`

**Assertion**: `exportReceipt('monday lunch', 'Receipt with spaces', tmpDir)` creates a file at `<tmpDir>/monday lunch.txt` with content `'Receipt with spaces'`

**Pre-fix code behavior**:
```ts
execSync(`echo Receipt with spaces > <tmpDir>/monday lunch.txt`);
// Shell word-splits the redirect target:
// 'monday' is the command, 'lunch.txt' becomes trailing arg
// File written to /current/dir/monday instead (incorrect)
```

**Post-fix code behavior**:
```ts
const target = path.join(tmpDir, 'monday lunch.txt');
fs.writeFileSync(target, 'Receipt with spaces');
// No shell involved; file written to exact path with spaces (correct)
```

## References

- `src/split.ts:10-12` — Change 1: floor + remainder algorithm
- `src/discount.ts:5-8` — Change 2: discount bounds check
- `src/discount.ts:12-15` — Change 3: tip validation
- `src/cli.ts:38-43` — Change 4: try-catch for validation errors
- `src/export.ts:8-11` — Change 5: fs.writeFileSync instead of execSync
