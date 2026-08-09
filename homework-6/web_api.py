"""FastAPI application backing the dashboard.

It triggers runs and serves the files in ``shared/`` — it never recomputes a
decision, so the dashboard and the terminal report can never disagree.
Host and port are uvicorn's concern: ``uvicorn web_api:app`` on 127.0.0.1:8000.
"""

from __future__ import annotations

import logging
from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

import orchestrator
from pipeline.reporting import SUMMARY_FILENAME, read_results
from pipeline.envelope import read_json

logger = logging.getLogger("web_api")

FRONTEND_DIR = Path(__file__).resolve().parent / "frontend"
DEFAULT_INPUT = Path(__file__).resolve().parent / "sample-transactions.json"


def create_app(shared_dir: Path = Path("shared")) -> FastAPI:
    """Build the FastAPI application serving ``shared_dir``."""
    shared_dir = Path(shared_dir)
    app = FastAPI(title="Transaction Pipeline", version="1.0.0")

    def summary_path() -> Path:
        return shared_dir / "results" / SUMMARY_FILENAME

    @app.post("/api/run")
    def run_pipeline_endpoint() -> JSONResponse:
        try:
            summary = orchestrator.run_pipeline(DEFAULT_INPUT, shared_dir)
        except Exception:
            # Logged without payload contents.
            logger.exception("pipeline run failed")
            return JSONResponse(
                status_code=500, content={"error": "pipeline run failed"}
            )
        return JSONResponse(status_code=200, content=summary)

    @app.get("/api/summary")
    def get_summary() -> JSONResponse:
        path = summary_path()
        if not path.exists():
            return JSONResponse(
                status_code=404, content={"error": "no pipeline run found"}
            )
        return JSONResponse(status_code=200, content=read_json(path))

    @app.get("/api/results")
    def get_results() -> JSONResponse:
        return JSONResponse(status_code=200, content=read_results(shared_dir))

    @app.get("/api/results/{transaction_id}")
    def get_result(transaction_id: str) -> JSONResponse:
        path = shared_dir / "results" / f"{transaction_id}.json"
        if transaction_id == Path(SUMMARY_FILENAME).stem or not path.exists():
            return JSONResponse(
                status_code=404,
                content={"error": f"transaction {transaction_id} not found"},
            )
        return JSONResponse(status_code=200, content=read_json(path))

    # Mounted last so the API routes above are matched first.
    FRONTEND_DIR.mkdir(parents=True, exist_ok=True)
    app.mount(
        "/", StaticFiles(directory=FRONTEND_DIR, html=True), name="frontend"
    )
    return app


app = create_app()
