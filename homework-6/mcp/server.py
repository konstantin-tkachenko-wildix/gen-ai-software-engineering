"""FastMCP server exposing the pipeline's results to other tools.

Read-only over ``shared/results/``: it never triggers a run and never reads
``shared/input/`` or any raw payload, so only already-masked fields leave here.
"""

from __future__ import annotations

import sys
from pathlib import Path

# Imported before the repository root joins sys.path so `mcp` unambiguously
# resolves to the installed SDK, not this directory.
from mcp.server.fastmcp import FastMCP

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    # Appended, never prepended, for the same reason.
    sys.path.append(str(REPO_ROOT))

from pipeline.envelope import read_json  # noqa: E402
from pipeline.reporting import SUMMARY_FILENAME  # noqa: E402

SHARED_DIR = REPO_ROOT / "shared"
RESULTS_DIR = SHARED_DIR / "results"

LIST_FIELDS = (
    "transaction_id",
    "status",
    "terminal_stage",
    "risk_score",
    "risk_band",
    "settled_amount",
    "reason",
)

mcp = FastMCP("pipeline-status")


@mcp.tool()
def get_transaction_status(transaction_id: str) -> dict:
    """Return the terminal result for one transaction id.

    Returns a structured miss rather than raising, because MCP clients surface
    exceptions poorly.
    """
    if not RESULTS_DIR.exists():
        return {"found": False, "message": "no pipeline run found"}
    path = RESULTS_DIR / f"{transaction_id}.json"
    if transaction_id == Path(SUMMARY_FILENAME).stem or not path.is_file():
        return {"found": False, "message": f"no result for transaction {transaction_id}"}
    result = read_json(path)
    return {"found": True, **result}


@mcp.tool()
def list_pipeline_results() -> dict:
    """List every terminal result of the latest run, sorted by transaction id."""
    if not RESULTS_DIR.exists():
        return {"count": 0, "results": []}
    records = [
        read_json(path)
        for path in sorted(RESULTS_DIR.glob("*.json"))
        if path.name != SUMMARY_FILENAME
    ]
    results = [
        {field: record.get(field) for field in LIST_FIELDS} for record in records
    ]
    results.sort(key=lambda entry: str(entry["transaction_id"]))
    return {"count": len(results), "results": results}


@mcp.resource("pipeline://summary")
def pipeline_summary() -> str:
    """The latest run summary as readable plain text."""
    path = RESULTS_DIR / SUMMARY_FILENAME
    if not path.is_file():
        return "No pipeline run found."
    summary = read_json(path)

    lines = [
        f"Run id:        {summary.get('run_id')}",
        f"Started at:    {summary.get('started_at')}",
        f"Finished at:   {summary.get('finished_at')}",
        f"Duration:      {summary.get('duration_seconds')}s",
        f"Input records: {summary.get('input_count')}",
        "",
        "Counts by status:",
    ]
    for status, count in sorted(summary.get("counts_by_status", {}).items()):
        lines.append(f"  {status}: {count}")
    lines.append("")
    lines.append("Counts by risk band:")
    for band, count in summary.get("counts_by_risk_band", {}).items():
        lines.append(f"  {band}: {count}")
    lines.append("")
    lines.append(f"Settled total: {summary.get('settled_total_usd')} USD")
    lines.append("")
    rejections = summary.get("rejections", [])
    if rejections:
        lines.append("Rejections:")
        for entry in rejections:
            lines.append(
                f"  {entry.get('transaction_id')} [{entry.get('stage')}]: "
                f"{entry.get('reason')}"
            )
    else:
        lines.append("Rejections: none")
    return "\n".join(lines)


if __name__ == "__main__":
    mcp.run()
