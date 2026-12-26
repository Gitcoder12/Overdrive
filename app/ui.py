"""Self-contained interactive web workbench for Overdrive served at GET /."""

from __future__ import annotations

WORKBENCH_HTML = r"""<!DOCTYPE html>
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
    .wrap { max-width: 1120px; margin: 0 auto; padding: 28px 20px 60px; }
    header { display: flex; justify-content: space-between; align-items: flex-start; gap: 16px; flex-wrap: wrap; margin-bottom: 18px; }
    h1 { margin: 0; font-size: 1.7rem; letter-spacing: -0.02em; }
    .subtitle { color: var(--muted); font-size: 0.93rem; margin-top: 4px; max-width: 680px; }
    .pill {
      display: inline-flex; align-items: center; gap: 8px; padding: 7px 13px;
      border-radius: 999px; background: var(--surface); border: 1px solid var(--border);
      font-size: 0.82rem; color: var(--text); white-space: nowrap;
    }
    .dot { width: 9px; height: 9px; border-radius: 50%; background: var(--muted); flex-shrink: 0; }
    .dot-ready { background: var(--low); box-shadow: 0 0 8px rgba(52,211,153,.55); }
    .dot-warn { background: var(--med); box-shadow: 0 0 8px rgba(251,191,36,.45); }
    .dot-error { background: var(--high); box-shadow: 0 0 8px rgba(248,113,113,.55); }
    .links { font-size: 0.82rem; color: var(--muted); margin-top: 8px; }
    .links a { color: var(--accent); text-decoration: none; }
    .links a:hover { text-decoration: underline; }
    .banner {
      margin-bottom: 18px; padding: 12px 15px; border-radius: 12px;
      font-size: 0.88rem; line-height: 1.45;
    }
    .banner code {
      background: rgba(11,15,23,.55); padding: 1px 6px; border-radius: 5px;
      font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace; font-size: 0.83rem;
    }
    .banner-setup {
      background: rgba(248,113,113,.12); border: 1px solid rgba(248,113,113,.45); color: #fecaca;
    }
    .banner-setup strong { color: var(--high); }
    .demo-banner {
      background: rgba(251,191,36,.12); border: 1px solid rgba(251,191,36,.42); color: #fde68a;
    }
    .demo-banner strong { color: var(--med); }
    .grid { display: grid; grid-template-columns: 1fr 1.15fr; gap: 20px; align-items: start; }
    @media (max-width: 860px) { .grid { grid-template-columns: 1fr; } }
    .card {
      background: var(--surface); border: 1px solid var(--border);
      border-radius: 14px; padding: 20px;
    }
    .step-row {
      display: flex; justify-content: space-between; align-items: center;
      gap: 10px; flex-wrap: wrap; margin-bottom: 8px;
    }
    .step-label {
      display: block; font-size: 0.9rem; font-weight: 700; color: var(--text); margin: 0;
    }
    .step-block { margin-bottom: 16px; }
    .field-meta {
      display: flex; justify-content: space-between; align-items: center;
      gap: 8px; margin-top: 6px; font-size: 0.78rem; color: var(--muted);
    }
    .field-meta.warn { color: var(--med); }
    .field-meta.bad { color: var(--high); }
    textarea, input[type="password"] {
      width: 100%; background: var(--surface-2); color: var(--text);
      border: 1px solid var(--border); border-radius: 10px; padding: 11px 12px;
      font-family: inherit; font-size: 0.92rem;
    }
    textarea { resize: vertical; }
    textarea:focus, input[type="password"]:focus {
      outline: none; border-color: var(--accent); box-shadow: 0 0 0 2px rgba(56,189,248,.18);
    }
    textarea.mono { font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace; font-size: 0.83rem; }
    .presets { display: flex; gap: 7px; flex-wrap: wrap; margin-bottom: 10px; }
    .mini-actions { display: flex; gap: 6px; flex-wrap: wrap; }
    button {
      cursor: pointer; border-radius: 8px; font-weight: 600; font-size: 0.83rem;
      border: 1px solid var(--border); padding: 7px 11px; transition: 0.15s;
    }
    .btn-ghost { background: var(--surface-2); color: var(--text); }
    .btn-ghost:hover { border-color: var(--accent); color: var(--accent); }
    .btn-chip.active {
      background: rgba(56,189,248,.16); border-color: var(--accent); color: var(--accent);
    }
    .btn-mini { padding: 4px 9px; font-size: 0.76rem; }
    .btn-primary {
      width: 100%; padding: 12px 16px;
      background: var(--accent); color: #06131f; border-color: var(--accent); font-size: 0.96rem;
    }
    .btn-primary:hover { filter: brightness(1.08); }
    .btn-primary:disabled { opacity: 0.55; cursor: not-allowed; }
    .shortcut-hint { text-align: center; font-size: 0.78rem; color: var(--muted); margin-top: 7px; }
    .report-head {
      display: flex; justify-content: space-between; align-items: center;
      gap: 10px; margin-bottom: 12px;
    }
    .empty-state {
      background: var(--surface-2); border: 1px dashed var(--border);
      border-radius: 12px; padding: 18px; color: var(--muted); font-size: 0.9rem;
    }
    .empty-state p { margin: 0 0 10px; }
    .empty-state ul { margin: 0 0 12px; padding-left: 18px; }
    .empty-state li { margin-bottom: 4px; }
    .bn {
      background: var(--surface-2); border: 1px solid var(--border);
      border-radius: 10px; padding: 14px; margin-bottom: 12px;
    }
    .bn-head { display: flex; justify-content: space-between; align-items: center; gap: 10px; margin-bottom: 6px; }
    .bn-title { font-weight: 700; font-size: 0.97rem; }
    .badge {
      font-size: 0.71rem; text-transform: uppercase; font-weight: 700;
      padding: 3px 8px; border-radius: 6px; letter-spacing: 0.04em;
    }
    .sev-high { background: rgba(248,113,113,.16); color: var(--high); border: 1px solid rgba(248,113,113,.4); }
    .sev-medium { background: rgba(251,191,36,.16); color: var(--med); border: 1px solid rgba(251,191,36,.4); }
    .sev-low { background: rgba(52,211,153,.16); color: var(--low); border: 1px solid rgba(52,211,153,.4); }
    .meta { font-size: 0.85rem; color: var(--muted); margin: 4px 0; }
    .meta strong { color: var(--text); }
    .bar-wrap { height: 6px; background: #0e1420; border-radius: 999px; overflow: hidden; margin-top: 8px; }
    .bar { height: 100%; background: var(--accent); }
    .report-footer {
      margin-top: 14px; padding: 10px 12px; border-radius: 9px;
      background: #0d1320; border: 1px solid var(--border);
      display: flex; justify-content: space-between; align-items: center; gap: 10px; flex-wrap: wrap;
      font-size: 0.79rem; color: var(--muted);
    }
    .report-footer code { font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace; color: var(--text); }
    .error {
      color: #fecaca; background: rgba(248,113,113,.12); border: 1px solid rgba(248,113,113,.4);
      padding: 13px 14px; border-radius: 10px; font-size: 0.89rem;
    }
    .error strong { color: var(--high); display: block; margin-bottom: 4px; }
    .error ul { margin: 6px 0 0; padding-left: 18px; }
    .loading-box {
      padding: 16px; border-radius: 10px; background: var(--surface-2);
      border: 1px solid var(--border); color: var(--muted); font-size: 0.9rem;
    }
    .inline-note { font-size: 0.78rem; color: var(--muted); }
    .inline-note.bad { color: var(--high); }
    .inline-note.ok { color: var(--low); }
    [hidden] { display: none !important; }
  </style>
</head>
<body>
  <div class="wrap">
    <header>
      <div>
        <h1>Overdrive</h1>
        <div class="subtitle">Describe any workflow and optional metrics to get top ranked bottlenecks, root-cause hypotheses, and practical fixes.</div>
        <div class="links">
          <a href="/docs" target="_blank" rel="noopener">OpenAPI Docs</a> ·
          <a href="/health" target="_blank" rel="noopener">Health</a> ·
          <a href="/traces" target="_blank" rel="noopener">Recent Traces</a>
        </div>
      </div>
      <div class="pill" id="status-pill">
        <span class="dot" id="status-dot"></span>
        <span id="provider-badge">Checking provider…</span>
      </div>
    </header>

    <div id="status-banner" class="banner" hidden></div>

    <div class="grid">
      <section class="card">
        <div class="step-block">
          <div class="step-row">
            <label class="step-label" for="process">1. Describe the workflow you want to speed up</label>
          </div>
          <div class="presets" role="group" aria-label="Quick-start workflow presets">
            <button class="btn-ghost btn-chip" data-preset="fulfillment" type="button" onclick="loadPreset('fulfillment')">E-Commerce Fulfillment</button>
            <button class="btn-ghost btn-chip" data-preset="cicd" type="button" onclick="loadPreset('cicd')">SaaS CI/CD Release</button>
            <button class="btn-ghost btn-chip" data-preset="support" type="button" onclick="loadPreset('support')">Enterprise Support Desk</button>
            <button class="btn-ghost" type="button" onclick="clearWorkflow()">Clear</button>
          </div>
          <textarea
            id="process"
            rows="6"
            maxlength="5000"
            placeholder="Describe each step of your workflow, where handoffs happen, and where delays or rework show up (at least 10 characters)…"
          ></textarea>
          <div id="char-counter" class="field-meta">0 / 5000 chars · min 10</div>
        </div>

        <div class="step-block">
          <div class="step-row">
            <label class="step-label" for="data">2. Optional metrics / numbers (JSON — leave blank if you don't have any)</label>
            <div class="mini-actions">
              <button class="btn-ghost btn-mini" type="button" onclick="formatJsonField()">Format JSON</button>
              <button class="btn-ghost btn-mini" type="button" onclick="clearDataField()">Clear</button>
            </div>
          </div>
          <textarea
            id="data"
            class="mono"
            rows="5"
            placeholder='{"daily_orders": 500, "avg_wait_hours": 12}'
          ></textarea>
          <div id="json-status" class="inline-note"></div>
        </div>

        <div id="api-key-group" class="step-block" hidden>
          <div class="step-row">
            <label class="step-label" for="api-key">API Key (required by this server)</label>
          </div>
          <input id="api-key" type="password" autocomplete="off" placeholder="Enter your X-API-Key value" />
        </div>

        <button id="run-btn" class="btn-primary" type="button" onclick="runAnalysis()">3. Analyze Bottlenecks</button>
        <div class="shortcut-hint">Shortcut: Ctrl+Enter (or ⌘+Enter) to analyze</div>
      </section>

      <section class="card">
        <div class="report-head">
          <label class="step-label">Ranked Bottleneck Report</label>
          <button id="copy-btn" class="btn-ghost btn-mini" type="button" onclick="copyReport()" hidden>Copy Report</button>
        </div>
        <div id="output">
          <div class="empty-state">
            <p><strong>Ready when you are.</strong> We pre-loaded an example workflow on the left so you can test Overdrive in one click.</p>
            <ul>
              <li><strong>3–7 ranked bottlenecks</strong> ordered from highest to lowest impact</li>
              <li><strong>Root-cause hypotheses</strong> separated from assumptions that need measurement</li>
              <li><strong>Practical fixes</strong> with severity badges and confidence scores</li>
            </ul>
            <p style="margin-bottom:0">Click <strong>3. Analyze Bottlenecks</strong> to run the pre-loaded example, or paste your own workflow.</p>
          </div>
        </div>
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

    let lastHealth = null;
    let lastReport = null;

    function escapeHtml(text) {
      return String(text).replace(/[&<>"']/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
    }

    function setActivePresetChip(activeKey) {
      document.querySelectorAll(".btn-chip").forEach(chip => {
        const isActive = chip.dataset.preset === activeKey;
        chip.classList.toggle("active", isActive);
        chip.setAttribute("aria-pressed", isActive ? "true" : "false");
      });
    }

    function updateCharCounter() {
      const raw = document.getElementById("process").value;
      const trimmedLen = raw.trim().length;
      const len = raw.length;
      const counter = document.getElementById("char-counter");
      counter.textContent = `${len} / 5000 chars · min 10`;
      counter.classList.remove("warn", "bad");
      if (len > 5000) {
        counter.classList.add("bad");
      } else if (trimmedLen < 10) {
        counter.classList.add("warn");
      }
    }

    function setJsonStatus(message, tone) {
      const el = document.getElementById("json-status");
      el.textContent = message;
      el.className = "inline-note" + (tone ? " " + tone : "");
    }

    function loadPreset(key) {
      const preset = PRESETS[key];
      if (!preset) return;
      document.getElementById("process").value = preset.process;
      document.getElementById("data").value = JSON.stringify(preset.data, null, 2);
      setActivePresetChip(key);
      updateCharCounter();
      setJsonStatus("", "");
    }

    function clearWorkflow() {
      document.getElementById("process").value = "";
      document.getElementById("data").value = "";
      setActivePresetChip("");
      updateCharCounter();
      setJsonStatus("", "");
      document.getElementById("process").focus();
    }

    function clearDataField() {
      document.getElementById("data").value = "";
      setJsonStatus("", "");
    }

    function formatJsonField() {
      const el = document.getElementById("data");
      const raw = el.value.trim();
      if (!raw) {
        setJsonStatus("Metrics field is blank (optional).", "");
        return;
      }
      try {
        const parsed = JSON.parse(raw);
        if (parsed === null || Array.isArray(parsed) || typeof parsed !== "object") {
          setJsonStatus('Metrics must be a JSON object, e.g. {"daily_orders": 500}.', "bad");
          return;
        }
        el.value = JSON.stringify(parsed, null, 2);
        setJsonStatus("Formatted valid JSON object.", "ok");
      } catch {
        setJsonStatus("Could not format: check for missing quotes, commas, or braces.", "bad");
      }
    }

    function showApiKeyField(focusField) {
      const group = document.getElementById("api-key-group");
      group.hidden = false;
      if (focusField) {
        document.getElementById("api-key").focus();
      }
    }

    async function refreshHealth() {
      const dot = document.getElementById("status-dot");
      const badge = document.getElementById("provider-badge");
      const banner = document.getElementById("status-banner");
      try {
        const res = await fetch("/health");
        if (!res.ok) throw new Error("HTTP " + res.status);
        const body = await res.json();
        lastHealth = body;

        const isReady = Boolean(body.provider_ready);
        const isDemo = Boolean(body.demo_mode || body.provider === "demo");

        if (body.auth_required) {
          showApiKeyField(false);
        }

        dot.className = "dot " + (isReady && !isDemo ? "dot-ready" : "dot-warn");

        if (!isReady) {
          badge.textContent = `Provider: ${body.provider} (setup needed) · Read-only advisor`;
          const hint = body.provider_setup_hint || "Configure an API key in .env, or start with LLM_PROVIDER=demo (make demo).";
          banner.className = "banner banner-setup";
          banner.innerHTML = `<strong>Setup Required:</strong> ${escapeHtml(hint)}`;
          banner.hidden = false;
        } else if (isDemo) {
          badge.textContent = "Simulated Demo Mode · Read-only advisor";
          banner.className = "banner demo-banner";
          banner.innerHTML = "<strong>Simulated Demo Mode:</strong> Ready to run right now with no API key required. Results use local deterministic heuristics — configure a live LLM provider in <code>.env</code> for full AI synthesis.";
          banner.hidden = false;
        } else {
          badge.textContent = `Provider: ${body.provider} · Read-only advisor`;
          banner.hidden = true;
          banner.innerHTML = "";
        }
      } catch {
        lastHealth = null;
        dot.className = "dot dot-error";
        badge.textContent = "Service unreachable";
        banner.className = "banner banner-setup";
        banner.innerHTML = "<strong>Service unreachable:</strong> Could not reach <code>/health</code>. Verify that the Overdrive server is running.";
        banner.hidden = false;
      }
    }

    function renderError(title, message, items) {
      const listHtml = Array.isArray(items) && items.length
        ? "<ul>" + items.map(item => `<li>${escapeHtml(item)}</li>`).join("") + "</ul>"
        : "";
      return `<div class="error"><strong>${escapeHtml(title)}</strong>${escapeHtml(message)}${listHtml}</div>`;
    }

    function formatValidationItem(err) {
      const locParts = Array.isArray(err.loc) ? err.loc.filter(p => p !== "body") : [];
      const fieldMap = { process: "Workflow description", data: "Metrics JSON" };
      const field = locParts.length ? (fieldMap[String(locParts[0])] || String(locParts.join("."))) : "Input";
      const msg = String(err.msg || "Invalid value").replace(/^Value error,\s*/i, "");
      return `${field}: ${msg}`;
    }

    function formatApiError(httpStatus, body) {
      const detail = body && body.detail !== undefined ? body.detail : null;
      if (httpStatus === 401) {
        showApiKeyField(true);
        return renderError(
          "API key required",
          "This server requires a valid API key. Enter it in the API Key field on the left and try again."
        );
      }
      if (httpStatus === 422 && Array.isArray(detail)) {
        return renderError(
          "Please check your input",
          "Fix the highlighted issues before running analysis:",
          detail.map(formatValidationItem)
        );
      }
      if (httpStatus === 503) {
        const hint = (lastHealth && lastHealth.provider_setup_hint)
          || "Set the API key for your chosen provider in .env, or start with LLM_PROVIDER=demo (make demo) for zero-key testing.";
        return renderError("Provider setup required", hint);
      }
      if (httpStatus === 429) {
        return renderError(
          "Rate limit reached",
          typeof detail === "string" ? detail : "Too many requests right now. Wait a moment and try again."
        );
      }
      if (httpStatus === 400) {
        return renderError(
          "Request blocked by safety check",
          typeof detail === "string" ? detail : "Remove any API keys, tokens, or secrets from the workflow text and retry."
        );
      }
      if (httpStatus === 502) {
        return renderError(
          "Provider response could not be validated",
          typeof detail === "string" ? detail : "The LLM provider returned an unusable response. Please retry."
        );
      }
      if (typeof detail === "string" && detail.trim()) {
        return renderError(`Request error (HTTP ${httpStatus})`, detail);
      }
      return renderError(`Request failed (HTTP ${httpStatus})`, "An unexpected error occurred while running the analysis.");
    }

    function buildPlainTextReport(report) {
      const lines = [
        "Overdrive Bottleneck Report",
        `Provider: ${report.provider}`,
        "",
        "Summary:",
        report.summary,
        "",
        "Ranked Bottlenecks:"
      ];
      (report.bottlenecks || []).forEach(b => {
        lines.push(
          `${b.rank}. ${b.name} [${String(b.severity).toUpperCase()}] (Confidence: ${Math.round(b.confidence * 100)}%)`,
          `   Root-cause hypothesis: ${b.root_cause}`,
          `   Proposed fix: ${b.fix}`,
          `   ROI estimate: ${b.roi_estimate}`,
          ""
        );
      });
      if (report.trace) {
        lines.push(`Trace ID: ${report.trace.trace_id} | Safety: ${report.trace.safety_status} | Latency: ${report.trace.duration_ms.toFixed(1)} ms`);
      }
      return lines.join("\n").trim();
    }

    async function copyReport() {
      if (!lastReport) return;
      const btn = document.getElementById("copy-btn");
      const text = buildPlainTextReport(lastReport);
      try {
        await navigator.clipboard.writeText(text);
        btn.textContent = "Copied!";
        setTimeout(() => { btn.textContent = "Copy Report"; }, 1800);
      } catch {
        btn.textContent = "Copy failed";
        setTimeout(() => { btn.textContent = "Copy Report"; }, 1800);
      }
    }

    async function runAnalysis() {
      const btn = document.getElementById("run-btn");
      const out = document.getElementById("output");
      const copyBtn = document.getElementById("copy-btn");
      const processText = document.getElementById("process").value;
      const trimmedProcess = processText.trim();

      if (trimmedProcess.length < 10) {
        copyBtn.hidden = true;
        out.innerHTML = renderError(
          "Workflow description is too short",
          "Enter at least 10 characters describing the steps and delays in your workflow, or choose a preset above."
        );
        return;
      }
      if (processText.length > 5000) {
        copyBtn.hidden = true;
        out.innerHTML = renderError(
          "Workflow description is too long",
          "Keep the workflow description under 5,000 characters."
        );
        return;
      }

      let parsedData = null;
      const rawData = document.getElementById("data").value.trim();
      if (rawData) {
        try {
          parsedData = JSON.parse(rawData);
        } catch {
          copyBtn.hidden = true;
          out.innerHTML = renderError(
            "Invalid JSON in Step 2 (Metrics)",
            'Check for missing quotes, commas, or braces — or click Clear to leave metrics blank. Example: {"daily_orders": 500, "avg_wait_hours": 12}'
          );
          return;
        }
        if (parsedData === null || Array.isArray(parsedData) || typeof parsedData !== "object") {
          copyBtn.hidden = true;
          out.innerHTML = renderError(
            "Metrics must be a JSON object",
            'Use key-value pairs inside curly braces, e.g. {"daily_orders": 500, "avg_wait_hours": 12}, or leave Step 2 blank.'
          );
          return;
        }
      }

      const headers = { "Content-Type": "application/json" };
      const apiKeyValue = document.getElementById("api-key").value.trim();
      if (apiKeyValue) {
        headers["X-API-Key"] = apiKeyValue;
      }

      btn.disabled = true;
      btn.textContent = "Analyzing…";
      copyBtn.hidden = true;
      lastReport = null;
      out.innerHTML = '<div class="loading-box">Analyzing workflow for bottlenecks…</div>';

      try {
        const res = await fetch("/analyze", {
          method: "POST",
          headers,
          body: JSON.stringify({ process: processText, data: parsedData })
        });
        const rawText = await res.text();
        let body = {};
        try { body = rawText ? JSON.parse(rawText) : {}; }
        catch { body = { detail: rawText || ("HTTP " + res.status) }; }

        if (!res.ok) {
          out.innerHTML = formatApiError(res.status, body);
          return;
        }

        lastReport = body;
        copyBtn.hidden = false;
        copyBtn.textContent = "Copy Report";

        const demoNotice = String(body.provider || "").startsWith("demo:")
          ? '<div class="banner demo-banner" style="margin-bottom:12px;"><strong>Simulated Demo Mode:</strong> Generated by local deterministic heuristics (<code>' + escapeHtml(body.provider) + '</code>). No live LLM was called.</div>'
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

        const footer = body.trace ? `
          <div class="report-footer">
            <span>Provider: <code>${escapeHtml(body.provider)}</code> · Safety: <code>${escapeHtml(body.trace.safety_status)}</code> · ${body.trace.duration_ms.toFixed(1)} ms</span>
            <span>Trace: <code>${escapeHtml(body.trace.trace_id)}</code></span>
          </div>
        ` : "";

        out.innerHTML = `${demoNotice}<p style="margin-top:0">${escapeHtml(body.summary)}</p>${cards}${footer}`;
      } catch (err) {
        out.innerHTML = renderError("Connection failed", "Could not reach the Overdrive server: " + String(err));
      } finally {
        btn.disabled = false;
        btn.textContent = "3. Analyze Bottlenecks";
      }
    }

    document.getElementById("process").addEventListener("input", () => {
      setActivePresetChip("");
      updateCharCounter();
    });

    ["process", "data", "api-key"].forEach(id => {
      document.getElementById(id).addEventListener("keydown", event => {
        if ((event.ctrlKey || event.metaKey) && event.key === "Enter") {
          event.preventDefault();
          runAnalysis();
        }
      });
    });

    loadPreset("fulfillment");
    refreshHealth();
  </script>
</body>
</html>
"""
