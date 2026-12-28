# Overdrive

**Safety-gated, schema-validated operational bottleneck intelligence engine.**

Overdrive accepts an operational workflow description and optional structured telemetry JSON, runs a deterministic pre-flight safety gate, queries a pluggable LLM (or local zero-key demo) provider, enforces strict Pydantic output contracts, and returns a ranked bottleneck report with versioned workflow telemetry.

```mermaid
flowchart LR
    UI["Web Workbench (GET /) / API Client"] --> MW["32 KiB Body Limit Middleware"]
    MW --> VAL["Bounded JSON & Schema Validation"]
    VAL --> GATE["Pre-Flight Safety Gate (Secret Block + Injection Flag + Advisory-Only)"]
    GATE --> PROV["Pluggable Provider (Anthropic / OpenAI / Google GenAI / Groq / Ollama / Demo)"]
    PROV --> PARSE["Strict Single-JSON + Pydantic Rank Contract"]
    PARSE --> TRACE["Versioned Trace Store (GET /traces)"]
    TRACE --> OUT["Ranked Bottleneck Report"]
```

## Key Capabilities (`v1.1.0`)

- **Interactive Web Workbench (`GET /`)**: Try preset real-world operational pipelines (E-Commerce Fulfillment, SaaS CI/CD Release, Enterprise Support Desk) or paste custom workflows with zero frontend build step.
- **Zero-Key Runnable Demo Mode (`LLM_PROVIDER=demo`)**: Deterministic local heuristic provider (`demo:heuristic-v1`) so anyone can exercise the full API, safety gate, and trace pipeline immediately without configuring external API keys.
- **Pluggable Multi-Provider Layer**: Supports **Anthropic**, **OpenAI**, **Google Gemini (`google-genai` SDK)**, **Groq**, **local Ollama**, and **`demo`**.
- **Pre-Flight Safety Gate (`app/safety.py`)**: Blocks embedded API keys/private keys before external dispatch, flags prompt-injection patterns in telemetry, and strictly enforces `advisory_only` non-execution mode.
- **Defense-in-Depth Input & Output Contracts**:
  - 32 KiB raw HTTP body cap before JSON parsing (`RequestBodyLimitMiddleware`).
  - Bounded structured data (`<= 16 KiB`, max depth `8`, max `2,000` JSON nodes).
  - Prompt/data JSON isolation so user text cannot forge prompt delimiters.
  - Strict single-JSON-object decoding and contiguous `1..N` (`3..7`) ranked Pydantic response validation.
- **Versioned Workflow Telemetry (`app/telemetry.py`, `GET /traces`)**: Supports both bounded in-memory ring buffer and persistent SQLite WAL storage (`TRACE_DB_PATH`), indexed filtering (`?provider=...&status=...`), and OpenTelemetry GenAI semantic attribute export (`?format=otel`).
- **Multi-Provider Benchmarking, CPVR & Regression Gate (`app/benchmark.py`)**: Fairly compares providers on identical tasks, computes Cost-Per-Valid-Response (CPVR), classifies failures (`provider_error`, `malformed_json`, `schema_violation`, etc.), and runs a two-proportion z-test + bootstrap p95 latency shift regression detector.
- **Optional Production Guards (`app/main.py`, `app/config.py`)**: Constant-time API-key auth (`API_KEY` via `X-API-Key` or `Bearer`, never logged) and a thread-safe bounded LRU token-bucket rate limiter (`RATE_LIMIT_RPM`, `429`).

## Quickstart (Zero API Keys Required)

### Run Locally

```bash
git clone https://github.com/Gitcoder12/Overdrive.git
cd Overdrive
python -m venv .venv
# Linux/macOS: source .venv/bin/activate
# Windows PowerShell: .\.venv\Scripts\Activate.ps1
python -m pip install -e ".[dev]"

# Launch with built-in demo provider (or set ANTHROPIC_API_KEY / OPENAI_API_KEY / GOOGLE_API_KEY)
LLM_PROVIDER=demo uvicorn app.main:app --reload
```

Open:
- **Interactive Workbench:** `http://127.0.0.1:8000/`
- **OpenAPI / Swagger UI:** `http://127.0.0.1:8000/docs`
- **Health Check:** `http://127.0.0.1:8000/health`
- **Recent Sanitized Traces:** `http://127.0.0.1:8000/traces`

### Run with Docker

```bash
docker build -t overdrive .
docker run -p 8000:8000 -e LLM_PROVIDER=demo overdrive
```

## Windows PowerShell quickstart (zero API keys)

After activating the virtual environment and installing the development dependencies, select the built-in demo provider in the **same PowerShell session**:

```powershell
$env:LLM_PROVIDER = "demo"
python -m uvicorn app.main:app --reload
```

Then open `http://127.0.0.1:8000/`, choose one of the preset workflows, and select **Analyze Bottlenecks**. The demo returns a deterministic heuristic report and trace; it does not call a paid provider.

For macOS/Linux, the equivalent launch command is:

```bash
LLM_PROVIDER=demo python -m uvicorn app.main:app --reload
```

If you see a missing-provider-credential error, check that `LLM_PROVIDER` is set to `demo` in the terminal session that launches Uvicorn. Do not add a real API key just to try the demo.

## API Usage

```bash
curl -X POST http://127.0.0.1:8000/analyze \
  -H "Content-Type: application/json" \
  -d '{
    "process": "E-commerce fulfillment: nightly batch inventory sync, manual QA at 2 stations, carrier handoff.",
    "data": {"daily_orders": 1450, "qa_stations": 2, "avg_ship_hours": 19.2}
  }'
```

See [docs/USE_CASES.md](docs/USE_CASES.md) for additional domain scenarios across fulfillment, manufacturing, IT support, admissions, and software delivery.

## Configuration

| Variable | Description | Default |
|---|---|---|
| `LLM_PROVIDER` | `anthropic`, `openai`, `google`, `groq`, `ollama`, or `demo` | `anthropic` |
| `LLM_MODEL` | Optional model override (e.g., `gemini-2.5-flash`, `gpt-4o-mini`) | Adapter default |
| `MAX_TOKENS` | Completion token cap (`100`–`8000`) | `2000` |
| `PROVIDER_TIMEOUT_SECONDS` | Per-request timeout (`5`–`120`s) | `30.0` |
| `ANTHROPIC_API_KEY` / `OPENAI_API_KEY` / `GOOGLE_API_KEY` / `GROQ_API_KEY` | Provider credentials (only required for the selected remote provider) | `None` |
| `OLLAMA_BASE_URL` | Validated HTTP(S) Ollama host URL | `http://localhost:11434` |
| `TRACE_DB_PATH` | Optional SQLite WAL path for persistent traces (empty = in-memory ring buffer) | `""` |
| `API_KEY` | Optional API key enforced via constant-time comparison on `/analyze` and `/traces` | `None` |
| `RATE_LIMIT_RPM` | Optional per-client requests-per-minute limit (`0` disables) | `0` |

## Testing & Code Quality

```bash
pytest -v
ruff check app tests
mypy app
```

## Engineering Boundaries

- Overdrive produces **candidate root-cause hypotheses**, not verified operational facts or financial forecasts; unsupported ROI estimates default to `"Requires measurement"`.
- External actuation is intentionally disabled (`action_mode: "advisory_only"`).
- `LLM_PROVIDER=demo` is a deterministic heuristic analyzer for reproducible local testing and UI demos; configure a hosted or local LLM provider for deep domain synthesis.

## Tests & Experiments

Verified locally on Python 3.12 (`2026-12-28`):

| Suite | Exact Command | Verified Result |
|---|---|---|
| Full pytest suite | `pytest -q` | **102 passed, 0 failed** (`2.00s`) |

Covers the 32 KiB body-limit middleware, pre-flight secret/prompt-injection safety gate, strict Pydantic output contracts, zero-key `demo` heuristic provider, and versioned trace store.

## License

Apache License 2.0 — see [LICENSE](LICENSE).
