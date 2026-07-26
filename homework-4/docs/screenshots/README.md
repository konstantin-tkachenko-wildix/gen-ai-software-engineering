# Screenshots

Five images are expected here, referenced from `PR_DESCRIPTION.md`:

| File | What it should show |
|---|---|
| `pipeline-run.png` | The single `npm run ai:pipeline:claude` command starting all six agents in order, and its final summary |
| `agent-invocations.png` | `docs/agent-invocations.md` — six rows, ascending timestamps, three distinct models |
| `fixes.png` | The bug fixer's diff to `src/`, or `fix-summary.md` |
| `security-report.png` | `security-report.md` findings with severities and `file:line` references |
| `tests.png` | The generated suite green: 33 tests across 5 suites |

The raw terminal output of both runs is committed as `docs/claude-run.log` and
`docs/cursor-run/`, so the screenshots are visual confirmation of evidence that is
already in the repository.
