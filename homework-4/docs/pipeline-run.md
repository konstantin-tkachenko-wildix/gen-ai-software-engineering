# Pipeline Run Summary

| Field | Value |
|---|---|
| Date | 2026-07-26 |
| Tool | Claude Code |
| Baseline commit | `13aed0d` |
| BUG_ID | `001-bill-splitting-errors` |

---

## Phase Results

| # | Agent | Model | Output file | Gate |
|---|---|---|---|---|
| 1 | `bug-researcher` | `sonnet` | `research/codebase-research.md` | PASS — file exists and non-empty |
| 2 | `research-verifier` | `opus` | `research/verified-research.md` | PASS — `Result: PASS`, quality B (Sound) |
| 3 | `bug-planner` | `sonnet` | `implementation-plan.md` | PASS — 5 changes specified |
| 4 | `bug-fixer` | `haiku` | `fix-summary.md` + `src/` | PASS — `Overall Status: COMPLETE`, 17/17 tests green |
| 5 | `security-verifier` | `opus` | `security-report.md` | PASS — file exists and non-empty |
| 6 | `unit-test-generator` | `haiku` | `test-report.md` + `tests/` | PASS — 33/33 tests green |

All paths relative to `context/bugs/001-bill-splitting-errors/` unless under `src/` or `tests/`.

---

## Final `npm test` Summary

```
Test Suites: 5 passed, 5 total
Tests:       33 passed, 33 total
Snapshots:   0 total
Time:        ~2.5 s
```

16 new tests added (17 → 33 total) across 4 test files, plus 1 new test file (`tests/export.test.ts`).

---

## Model Fallbacks

None. Every phase ran on its designated model alias as specified in agent frontmatter and the adapter table. No fallbacks were required.

---

## Invocation Log

See `docs/agent-invocations.md` for per-phase timestamps.
