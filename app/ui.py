"""Self-contained interactive web workbench for Overdrive served at GET /."""

from __future__ import annotations

WORKBENCH_HTML = """<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>Overdrive — Operational Bottleneck Intelligence</title>
  <style>
    :root {
      --bg: #0b0f17;
      --surface: #121826;
      --surface-2: #192235;
      --border: #26324a;
      --text: #e6edf7;
      --muted: #93a4be;
      --accent: #38bdf8;
      --high: #f87171;
      --med: #fbbf24;
      --low: #34d399;
    }
    * { box-sizing: border-box; }
    body {
      margin: 0; font-family: ui-sans-serif, system-ui, -apple-system, Segoe UI, Roboto, sans-serif;
      background: var(--bg); color: var(--text); line-height: 1.5;
    }
    .wrap { max-width: 1080px; margin: 0 auto; padding: 28px 20px 60px; }
    header { display: flex; justify-content: space-between; align-items: center; gap: 16px; flex-wrap: wrap; margin-bottom: 24px; }
    h1 { margin: 0; font-size: 1.65rem; letter-spacing: -0.02em; }
    .subtitle { color: var(--muted); font-size: 0.92rem; margin-top: 4px; }
    .pill {
      display: inline-flex; align-items: center; gap: 8px; padding: 6px 12px;
      border-radius: 999px; background: var(--surface); border: 1px solid var(--border);
      font-size: 0.82rem; color: var(--muted);
    }
    .dot { width: 8px; height: 8px; border-radius: 50%; background: var(--low); }
    .grid { display: grid; grid-template-columns: 1fr 1.15fr; gap: 20px; }
    @media (max-width: 860px) { .grid { grid-template-columns: 1fr; } }
    .card {
      background: var(--surface); border: 1px solid var(--border);
      border-radius: 14px; padding: 20px;
    }
    label { display: block; font-size: 0.85rem; font-weight: 600; color: var(--muted); margin-bottom: 6px; }
    textarea {
      width: 100%; background: var(--surface-2); color: var(--text);
      border: 1px solid var(--border); border-radius: 10px; padding: 12px;
      font-family: inherit; font-size: 0.92rem; resize: vertical;
    }
    textarea.mono { font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace; font-size: 0.84rem; }
    .presets { display: flex; gap: 8px; flex-wrap: wrap; margin-bottom: 14px; }
    button {
      cursor: pointer; border-radius: 8px; font-weight: 600; font-size: 0.86rem;
      border: 1px solid var(--border); padding: 8px 12px; transition: 0.15s;
    }
    .btn-ghost { background: var(--surface-2); color: var(--text); }
    .btn-ghost:hover { border-color: var(--accent); color: var(--accent); }
    .btn-primary {
      width: 100%; margin-top: 14px; padding: 11px 16px;
      background: var(--accent); color: #06131f; border-color: var(--accent); font-size: 0.95rem;
    }
    .btn-primary:hover { filter: brightness(1.08); }
    .btn-primary:disabled { opacity: 0.55; cursor: not-allowed; }
    .bn {
      background: var(--surface-2); border: 1px solid var(--border);
      border-radius: 10px; padding: 14px; margin-bottom: 12px;
    }
    .bn-head { display: flex; justify-content: space-between; align-items: center; gap: 10px; margin-bottom: 6px; }
    .bn-title { font-weight: 700; font-size: 0.98rem; }
    .badge {
      font-size: 0.72rem; text-transform: uppercase; font-weight: 700;
      padding: 3px 8px; border-radius: 6px; letter-spacing: 0.04em;
    }
    .sev-high { background: rgba(248,113,113,.16); color: var(--high); border: 1px solid rgba(248,113,113,.4); }
    .sev-medium { background: rgba(251,191,36,.16); color: var(--med); border: 1px solid rgba(251,191,36,.4); }
    .sev-low { background: rgba(52,211,153,.16); color: var(--low); border: 1px solid rgba(52,211,153,.4); }
    .meta { font-size: 0.85rem; color: var(--muted); margin: 4px 0; }
    .meta strong { color: var(--text); }
    .bar-wrap { height: 6px; background: #0e1420; border-radius: 999px; overflow: hidden; margin-top: 8px; }
    .bar { height: 100%; background: var(--accent); }
    .trace-box {
      margin-top: 14px; padding: 10px 12px; border-radius: 8px;
      background: #0d1320; border: 1px solid var(--border);
      font-family: ui-monospace, monospace; font-size: 0.78rem; color: var(--muted);
    }
    .error { color: var(--high); background: rgba(248,113,113,.12); border: 1px solid rgba(248,113,113,.35); padding: 12px; border-radius: 10px; }
    .demo-banner {
      margin-bottom: 12px; padding: 10px 12px; border-radius: 10px;
      background: rgba(251,191,36,.12); border: 1px solid rgba(251,191,36,.4);
      color: var(--med); font-size: 0.84rem;
    }
    .links { font-size: 0.82rem; color: var(--muted); margin-top: 6px; }
    .links a { color: var(--accent); text-decoration: none; }
  </style>
</head>
<body>
  <div class="wrap">
    <header>
      <div>
        <h1>Overdrive</h1>
        <div class="subtitle">Safety-gated, schema-validated operational bottleneck intelligence</div>
        <div class="links">
          <a href="/docs">OpenAPI Docs</a> · <a href="/health">Health</a> · <a href="/traces">Recent Traces</a>
        </div>
      </div>
      <div class="pill"><span class="dot"></span><span id="provider-badge">Checking provider…</span></div>
    </header>

    <div class="grid">
      <section class="card">
        <label>Load a preset operational workflow</label>
        <div class="presets">
          <button class="btn-ghost" type="button" onclick="loadPreset('fulfillment')">E-Commerce Fulfillment</button>
          <button class="btn-ghost" type="button" onclick="loadPreset('cicd')">SaaS CI/CD Release</button>
          <button class="btn-ghost" type="button" onclick="loadPreset('support')">Enterprise Support Desk</button>
        </div>

        <label for="process">Process description</label>
        <textarea id="process" rows="6"></textarea>

        <label for="data" style="margin-top:12px;">Optional structured telemetry (JSON)</label>
        <textarea id="data" class="mono" rows="6"></textarea>

        <button id="run-btn" class="btn-primary" type="button" onclick="runAnalysis()">Analyze Bottlenecks</button>
      </section>

      <section class="card">
        <label>Ranked bottleneck report</label>
        <div id="output" class="subtitle">Select a preset or enter a process description, then click <strong>Analyze Bottlenecks</strong>.</div>
      </section>
    </div>
  </div>

  <script>
    const PRESETS = {
      fulfillment: {
        process: "E-commerce order fulfillment pipeline: customer checkout writes to order DB, nightly batch job syncs warehouse inventory, pickers wait for printed paper batch slips every 2 hours, manual QA inspection at 2 packing stations, then carrier handoff.",
        data: { daily_orders: 1450, inventory_sync_interval_min: 1440, stockout_rework_pct: 9.4, qa_stations: 2, avg_ship_hours: 19.2 }
      },
      cicd: {
        process: "SaaS engineering release pipeline: developers open PRs, full integration test suite runs sequentially on a single shared staging DB (48 min), manual security sign-off ticket waits in Jira queue, weekly Friday release train deploys all merged commits together.",
        data: { prs_per_week: 64, ci_duration_min: 48, flaky_test_rate_pct: 18, change_failure_rate_pct: 22, lead_time_hours: 96 }
      },
      support: {
        process: "Enterprise IT support workflow: tickets arrive via email and Slack, L1 triage manually copies logs into Jira, 62% escalate to L2 due to missing runbooks, L2 waits on DBA approval for read-only diagnostics, customer follow-ups stall over weekends.",
        data: { daily_tickets: 480, l1_agents: 10, escalation_rate_pct: 62, avg_resolution_hours: 26.5 }
      }
    };

    function loadPreset(key) {
      document.getElementById("process").value = PRESETS[key].process;
      document.getElementById("data").value = JSON.stringify(PRESETS[key].data, null, 2);
    }

    async function refreshHealth() {
      try {
        const res = await fetch("/health");
        const body = await res.json();
        document.getElementById("provider-badge").textContent = "Provider: " + body.provider + " · advisory_only";
      } catch {
        document.getElementById("provider-badge").textContent = "Service unreachable";
      }
    }

    function escapeHtml(text) {
      return String(text).replace(/[&<>"']/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
    }

    async function runAnalysis() {
      const btn = document.getElementById("run-btn");
      const out = document.getElementById("output");
      let parsedData = null;
      const rawData = document.getElementById("data").value.trim();
      if (rawData) {
        try { parsedData = JSON.parse(rawData); }
        catch (err) { out.innerHTML = '<div class="error">Invalid JSON in structured telemetry field.</div>'; return; }
      }
      btn.disabled = true;
      btn.textContent = "Analyzing…";
      out.innerHTML = '<div class="subtitle">Running safety gate, provider analysis, and strict Pydantic schema validation…</div>';
      try {
        const res = await fetch("/analyze", {
          method: "POST",
          headers: {"Content-Type": "application/json"},
          body: JSON.stringify({ process: document.getElementById("process").value, data: parsedData })
        });
        const rawText = await res.text();
        let body = {};
        try { body = rawText ? JSON.parse(rawText) : {}; }
        catch { body = { detail: rawText || ("HTTP " + res.status) }; }
        if (!res.ok) {
          out.innerHTML = '<div class="error">' + escapeHtml(JSON.stringify(body.detail || body)) + '</div>';
          return;
        }
        const demoBanner = String(body.provider || "").startsWith("demo:")
          ? '<div class="demo-banner"><strong>Simulated Demo Mode:</strong> Generated by local deterministic heuristics (<code>' + escapeHtml(body.provider) + '</code>). No live LLM was called.</div>'
          : "";
        const cards = (body.bottlenecks || []).map(b => `
          <div class="bn">
            <div class="bn-head">
              <div class="bn-title">#${b.rank} · ${escapeHtml(b.name)}</div>
              <span class="badge sev-${escapeHtml(b.severity)}">${escapeHtml(b.severity)}</span>
            </div>
            <div class="meta"><strong>Root-cause hypothesis:</strong> ${escapeHtml(b.root_cause)}</div>
            <div class="meta"><strong>Proposed fix:</strong> ${escapeHtml(b.fix)}</div>
            <div class="meta"><strong>ROI estimate:</strong> ${escapeHtml(b.roi_estimate)} · <strong>Confidence:</strong> ${(b.confidence * 100).toFixed(0)}%</div>
            <div class="bar-wrap"><div class="bar" style="width:${Math.round(b.confidence * 100)}%"></div></div>
          </div>
        `).join("");
        const trace = body.trace ? `
          <div class="trace-box">
            trace_id=${escapeHtml(body.trace.trace_id)} · schema=v${escapeHtml(body.trace.schema_version)} · provider=${escapeHtml(body.provider)} · safety=${escapeHtml(body.trace.safety_status)} · ${body.trace.duration_ms.toFixed(1)} ms
          </div>
        ` : "";
        out.innerHTML = `${demoBanner}<p style="margin-top:0">${escapeHtml(body.summary)}</p>${cards}${trace}`;
      } catch (err) {
        out.innerHTML = '<div class="error">Request failed: ' + escapeHtml(err) + '</div>';
      } finally {
        btn.disabled = false;
        btn.textContent = "Analyze Bottlenecks";
      }
    }

    loadPreset("fulfillment");
    refreshHealth();
  </script>
</body>
</html>
"""
