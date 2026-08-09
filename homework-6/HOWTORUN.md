# How to Run

Numbered, copy-pasteable steps from a clean checkout. Examples below use `python`; on some systems this
is `python3` or `py`.

> **Every command runs from `homework-6/`, not the repository root.** Run `cd homework-6` first. The
> pipeline, the web app, the tests and the slash commands all resolve paths and module names against the
> working directory, so from the repository root `uvicorn web_api:app` fails with
> `Could not import module "web_api"` and `python orchestrator.py` cannot find `sample-transactions.json`.
> If a command fails to find something, check this first.

## 1. Create and activate a virtual environment

```
python -m venv .venv
```

Windows (PowerShell):
```
.venv\Scripts\Activate.ps1
```

macOS / Linux:
```
source .venv/bin/activate
```

## 2. Install dependencies

```
pip install -r requirements.txt
```

This installs `fastapi`, `uvicorn[standard]`, `mcp[cli]`, `pytest`, `pytest-cov`, and `reportlab`
(used only by the presentation-to-PDF script). `pipeline/` itself imports only the standard library,
so the pipeline stages and their tests work even before this step — but the web dashboard, the MCP
server, and coverage measurement need it.

## 3. Activate the push-blocking coverage gate (one-time per clone)

```
python scripts/install_hooks.py
```

The hook itself is committed at **`.githooks/pre-push`** in the repository root. This command points
git at that directory by setting `core.hooksPath=.githooks` — nothing is copied into `.git/hooks/`,
so the file git executes is the same file you can read and review, and it cannot drift out of date.

The step is needed once per clone because `core.hooksPath` is *local* config, which git cannot
commit. Check status without changing anything:

```
python scripts/install_hooks.py --check
```

From then on `git push` runs the full test suite under coverage first and is rejected if coverage
falls below 80% — the threshold lives in exactly one place, `scripts/coverage_gate.py`, shared with
the Claude Code hook.

**Two things worth knowing:**

- `core.hooksPath` is **repository-wide**. It applies to every branch and directory in this repo, not
  only `homework-6/`. Any other hook you had in `.git/hooks/` is ignored while it is set.
- The hook resolves the repo root itself via `git rev-parse --show-toplevel`, so it works regardless
  of which directory you push from.

## 4. Run the pipeline

```
python orchestrator.py
```

This deletes and recreates `shared/`, loads `sample-transactions.json`, runs all five stages in
order, and prints a run report to stdout: a per-transaction table (status, terminal stage, risk score
and band, settled amount, reason), counts by status/stage/risk band, the settled total in USD, and
the list of rejections with reasons. It exits `0` on success. Afterwards, `shared/results/` holds one
`<TRANSACTION_ID>.json` per input record plus `run-summary.json`, and
`shared/audit/audit-log.jsonl` holds one line per (stage, transaction) decision.

Optional flags: `python orchestrator.py --input <path> --shared <path>` to point at a different input
file or working directory.

## 5. Run the web dashboard

```
cd homework-6            # if you are not already there
uvicorn web_api:app --reload
```

`web_api:app` is an import path resolved against the working directory, so running this from the
repository root fails with `Error loading ASGI app. Could not import module "web_api"`.

Then open **http://127.0.0.1:8000/** in a browser. The page is served from `frontend/` (plain HTML,
CSS, and vanilla JavaScript — no build step, no CDN). Click **Run pipeline** to trigger a run via
`POST /api/run`; the page then renders the same `shared/results/` data the terminal report and the MCP
server read — nothing is recomputed in the browser. Other endpoints: `GET /api/summary`,
`GET /api/results`, `GET /api/results/{transaction_id}`.

## 6. Run the tests with coverage

```
python -m pytest -q
```

`pytest.ini` already wires `--cov=pipeline --cov=orchestrator --cov=web_api --cov=mcp
--cov-report=term-missing`, so this one command runs the suite and prints per-file coverage. As
measured on this checkout: **309 tests passed**, **94.00% total coverage** (bar: >= 90%, gate: >=
80%).

For an HTML coverage report: `python -m pytest -q --cov-report=html` and open
`htmlcov/index.html`.

## 7. Validate transactions without running the full pipeline

```
python pipeline/validator.py --dry-run [input-file]
```

Read-only: applies every validation rule and prints a table of transaction id, amount, currency,
`VALID`/`INVALID`, and reason, plus total/valid/invalid counts. It never creates `shared/`, writes
audit records, or writes result files. Exit code `0` if every record is valid, `1` if any record is
invalid, `2` if the input file is missing or is not a JSON array. Defaults to
`sample-transactions.json` when no input file is given.

## 8. Register the MCP server

`mcp.json` (project root) already declares both servers this project uses:

```json
{
  "mcpServers": {
    "context7": { "command": "npx", "args": ["-y", "@upstash/context7-mcp@latest"] },
    "pipeline-status": { "command": "python", "args": ["mcp/server.py"] }
  }
}
```

**Claude Code does not pick this file up on its own.** It auto-loads only a file named `.mcp.json`
(dot-prefixed), so `mcp.json` must be passed explicitly. From `homework-6/`:

```
claude --mcp-config mcp.json --strict-mcp-config
```

- `--mcp-config mcp.json` loads `context7` and `pipeline-status`.
- `--strict-mcp-config` loads *only* those two, ignoring MCP servers configured globally on your
  machine. Optional, but it keeps the session — and any screenshot of it — to this project's servers.

Verify with `/mcp`; it should list both. Launch from `homework-6/`: `mcp.json` names `mcp/server.py`
by relative path, resolved against the working directory.

If you use it often, alias it in your PowerShell profile:

```powershell
function claude-hw6 { claude --mcp-config mcp.json --strict-mcp-config @args }
```

**Why not add a `.mcp.json` so no flag is needed?** That means two copies of the same config, and
editing one without the other loads a stale server list *silently* — Claude Code starts normally and
the servers are simply wrong. Forgetting the flag fails loudly instead: `/mcp` shows nothing and the
fix is obvious. `mcp.json` is also the filename the assignment specifies, so one file keeps the
deliverable unambiguous.

Once registered, `pipeline-status` exposes:

- tool `get_transaction_status(transaction_id)` — the terminal result for one transaction, or a
  structured `{"found": false, ...}` miss if there is no result or no run yet.
- tool `list_pipeline_results()` — every result, sorted by transaction id.
- resource `pipeline://summary` — the latest run summary as readable plain text.

The server reads `shared/results/` directly from its own file location (it never depends on the
client's working directory) and never triggers a run — run `python orchestrator.py` first if you want
it to have something to report.

## 9. Use the slash commands

**Important precondition:** the slash commands live in `homework-6/.claude/commands/`, so **Claude
Code must be started with `homework-6/` as its working directory** for `/build-from-spec`,
`/write-spec`, `/run-pipeline`, and `/validate-transactions` to resolve. Starting Claude Code from the
repository root (one level above `homework-6/`) will not find them.

From inside `homework-6/`:

- `/write-spec <brief-path>` — runs the `spec-writer` agent alone against a brief, producing
  `specification.md`.
- `/build-from-spec <brief-path> [--one-shot]` — runs the full four-agent chain (spec, code, tests,
  docs) end to end; checkpointed by default, or straight through with `--one-shot`.
- `/run-pipeline` — clears `shared/`, runs `python orchestrator.py`, and summarises the results
  (counts, rejections, flags, exit code).
- `/validate-transactions [input-file]` — runs the read-only dry-run validator and reports a table and
  counts grouped by failing rule.
