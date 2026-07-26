# HW4 Pipeline Run

- **Date:** 2026-07-26
- **Tool:** Cursor CLI (`cursor-agent`)
- **Baseline commit:** `bee28e3`
- **BUG_ID:** `001-bill-splitting-errors`
- **Baseline tests:** 4 suites / 17 tests passed

## Phases

| # | Agent | Model | Output file | Gate result |
|---|---|---|---|---|
| 1 | bug-researcher | claude-sonnet-5-medium | `research/codebase-research.md` | PASS (non-empty artifact) |
| 2 | research-verifier | claude-opus-5-thinking-high | `research/verified-research.md` | PASS — Research Quality **B (Sound)** |
| 3 | bug-planner | claude-sonnet-5-medium | `implementation-plan.md` | PASS (3 changes specified) |
| 4 | bug-fixer | composer-2.5 | `fix-summary.md` + `src/` | PASS — Overall Status **COMPLETE**; `npm test` green |
| 5 | security-verifier | claude-opus-5-thinking-high | `security-report.md` | PASS (artifact present) |
| 6 | unit-test-generator | composer-2.5 | `tests/` + `test-report.md` | PASS — `npm test` green |

Invocation timestamps (from `docs/agent-invocations.md`):

| # | Agent | Tier | Model | Tool | Started |
|---|---|---|---|---|---|
| 1 | bug-researcher | balanced | claude-sonnet-5-medium | cursor | 2026-07-26T17:14:43.209Z |
| 2 | research-verifier | deep-reasoning | claude-opus-5-thinking-high | cursor | 2026-07-26T17:18:34.111Z |
| 3 | bug-planner | balanced | claude-sonnet-5-medium | cursor | 2026-07-26T17:23:05.253Z |
| 4 | bug-fixer | fast-cheap | composer-2.5 | cursor | 2026-07-26T17:25:18.786Z |
| 5 | security-verifier | deep-reasoning | claude-opus-5-thinking-high | cursor | 2026-07-26T17:27:28.923Z |
| 6 | unit-test-generator | fast-cheap | composer-2.5 | cursor | 2026-07-26T17:32:55.207Z |

## Final `npm test`

```
Test Suites: 5 passed, 5 total
Tests:       31 passed, 31 total
Snapshots:   0 total
```

## Model fallbacks

None. Every phase ran on its pinned `model.cursor` id; adapter mapping matched agent frontmatter, and all ids were present in `cursor-agent --list-models`.
