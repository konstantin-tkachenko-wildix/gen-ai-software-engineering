"use strict";

/*
 * Dashboard behaviour. Vanilla JS, no dependencies, no build step.
 * Monetary values are rendered exactly as received: the strings are already
 * quantized decimals and reformatting them here would reintroduce binary
 * floating point. All rendering uses textContent, never innerHTML.
 */

const BAND_CLASSES = {
  LOW: "band-low",
  MEDIUM: "band-medium",
  HIGH: "band-high",
  CRITICAL: "band-critical",
};

function el(id) {
  return document.getElementById(id);
}

function setStatus(message) {
  el("run-status").textContent = message;
}

function cell(row, value, className) {
  const td = document.createElement("td");
  td.textContent = value === null || value === undefined ? "" : String(value);
  if (className) {
    td.className = className;
  }
  row.appendChild(td);
  return td;
}

function renderSummaryPanel(summary) {
  const panel = el("summary-panel");
  panel.textContent = "";
  if (!summary) {
    return;
  }
  const parts = [
    "Run " + summary.run_id,
    "started " + summary.started_at,
    "finished " + summary.finished_at,
    "duration " + summary.duration_seconds + "s",
    "input records " + summary.input_count,
  ];
  parts.forEach(function (text) {
    const span = document.createElement("span");
    span.className = "summary-item";
    span.textContent = text;
    panel.appendChild(span);
  });
}

function renderResults(results, summary) {
  const body = el("results-body");
  body.textContent = "";

  const byStatus = (summary && summary.counts_by_status) || {};
  const byBand = (summary && summary.counts_by_risk_band) || {};
  const settled = byStatus.SETTLED || 0;
  const rejected = byStatus.REJECTED || 0;
  const risky = (byBand.HIGH || 0) + (byBand.CRITICAL || 0);

  el("count-total").textContent = summary ? String(summary.input_count) : String(results.length);
  el("count-settled").textContent = String(settled);
  el("count-rejected").textContent = String(rejected);
  el("count-flagged").textContent = String(risky);
  el("settled-total").textContent = summary ? summary.settled_total_usd : "";

  renderSummaryPanel(summary);

  results.forEach(function (result) {
    const row = document.createElement("tr");
    cell(row, result.transaction_id, "mono");
    cell(
      row,
      result.status,
      result.status === "SETTLED" ? "status-settled" : "status-rejected"
    );
    cell(row, result.terminal_stage);
    cell(row, result.risk_score === null ? "" : result.risk_score, "mono");
    cell(row, result.risk_band, BAND_CLASSES[result.risk_band] || "");
    cell(row, result.settled_amount, "mono");
    cell(row, result.reason);
    body.appendChild(row);
  });

  el("empty-state").hidden = results.length > 0;
}

async function fetchJson(url) {
  const response = await fetch(url);
  const payload = await response.json();
  return { ok: response.ok, status: response.status, payload: payload };
}

async function loadExisting() {
  const summaryResponse = await fetchJson("/api/summary");
  if (summaryResponse.status === 404) {
    renderResults([], null);
    setStatus("No run yet.");
    return;
  }
  const resultsResponse = await fetchJson("/api/results");
  renderResults(
    resultsResponse.ok ? resultsResponse.payload : [],
    summaryResponse.ok ? summaryResponse.payload : null
  );
  setStatus("Showing the last run.");
}

async function runPipeline() {
  const button = el("run-button");
  button.disabled = true;
  setStatus("Running pipeline...");
  try {
    const runResponse = await fetch("/api/run", { method: "POST" });
    const summary = await runResponse.json();
    if (!runResponse.ok) {
      setStatus(summary.error || "Pipeline run failed.");
      return;
    }
    const resultsResponse = await fetchJson("/api/results");
    renderResults(resultsResponse.ok ? resultsResponse.payload : [], summary);
    setStatus("Run complete.");
  } catch (error) {
    setStatus(String(error.message || error));
  } finally {
    button.disabled = false;
  }
}

document.addEventListener("DOMContentLoaded", function () {
  el("run-button").addEventListener("click", runPipeline);
  loadExisting().catch(function (error) {
    setStatus(String(error.message || error));
  });
});
