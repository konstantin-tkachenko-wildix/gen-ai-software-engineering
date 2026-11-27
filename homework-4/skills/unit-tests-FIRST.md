# Skill: FIRST Unit Tests

Defines the FIRST properties every generated unit test must satisfy, how to check
them in this project, and the shape of the test report.

Used by: `agents/unit-test-generator.agent.md`.

---

## 1. FIRST

### F — Fast

A unit test runs in milliseconds. The whole suite must stay runnable on every
save, otherwise nobody runs it.

- No sleeps, timers, or waiting on wall-clock time.
- No network calls, no database, no spawning processes.
- Touch the filesystem only through a temp directory, and only when the unit
  under test is genuinely about the filesystem.

### I — Independent

A test passes alone, and passes in any order relative to its neighbours.

- No shared mutable module state between tests.
- No test depends on a value another test produced.
- Anything mutated in a test is restored in `afterEach`.
- Verify by running the file alone: `npx jest tests/<file>.test.ts`.

### R — Repeatable

The same test gives the same result on any machine, on any day.

- No `Date.now()`, `new Date()`, or `Math.random()` in assertions. Inject the
  value or freeze it.
- No dependence on locale, timezone, path separators, or environment variables
  that the test does not set itself.
- No dependence on files outside the repository.

### S — Self-validating

The test decides pass or fail on its own. A human never reads output to judge.

- Assert on values, never `console.log`.
- Assert one behaviour per test; a test that checks five things reports one
  failure and hides four.
- Assert exact expected values, not loose truthiness. `toBe(1000)` not
  `toBeGreaterThan(0)`.
- When asserting a throw, assert the message too: `toThrow(/positive integer/)`.

### T — Timely

The test is written together with the code change it covers, and it targets
that change.

- Cover the behaviour described in `fix-summary.md`, not the whole codebase.
- Every fixed bug gets a regression test that **fails against the old code and
  passes against the new**. State that reasoning in the report.
- Do not restate coverage the existing suite already provides.

## 2. Project conventions

- Framework: Jest with `ts-jest`, configured in `package.json`.
- Location: `tests/<module>.test.ts`, mirroring the `src/` module name.
- Import from source, not from `dist`: `import { splitEvenly } from '../src/split';`
- Group with `describe(<function name>)`, and name each `it(...)` as a sentence
  describing the behaviour, not the mechanics.
- Money is integer cents throughout. Assert cents, never floating-point pounds.
- Run with `npm test`.

## 3. Checklist before writing the report

Confirm each of these, per test file:

- [ ] Runs in milliseconds, no I/O beyond a temp dir
- [ ] Passes when its file is run alone
- [ ] Contains no clock, no randomness, no ambient environment dependency
- [ ] Every test asserts an exact value and one behaviour
- [ ] Every regression test provably fails against the pre-fix code
- [ ] Covers only code identified as changed in `fix-summary.md`

## 4. Required structure of `test-report.md`

```markdown
# Test Report: <bug id>

## Scope
Which changed files were covered, and what was deliberately left out.

## Generated Tests
| Test file | Test | Covers | Regression for |
|---|---|---|---|
| `tests/split.test.ts` | splits a bill that does not divide evenly | `src/split.ts:9` | Bug 1 |

## FIRST Compliance
| Property | How it is satisfied |
|---|---|
| Fast | ... |
| Independent | ... |
| Repeatable | ... |
| Self-validating | ... |
| Timely | ... |

## Test Run
Command, full summary line, and the pass/fail count. Paste the real output.

## Regression Evidence
For each regression test, the assertion and the value the pre-fix code produced.

## References
Every file:line the tests exercise.
```
