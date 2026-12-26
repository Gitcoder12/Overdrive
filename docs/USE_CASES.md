# Overdrive practical use cases

Overdrive accepts a plain-language process description and optional structured
JSON data, then returns **candidate bottlenecks and fixes** for a human to
investigate. These examples show suitable starting points for the current
`POST /analyze` API. They are example inputs, not measured results.

## 1. E-commerce order fulfillment

**Use it when:** orders are delayed between payment, inventory checks, picking,
packing, and dispatch.

Questions to investigate:
- Where do orders wait the longest?
- Are stock mismatches or manual checks creating rework?
- Are dispatch cut-off times causing avoidable delays?

Example request:

```json
{
  "process": "Analyze the order fulfillment workflow from payment confirmation through inventory allocation, picking, packing, and carrier handoff.",
  "data": {
    "orders_per_day": 850,
    "average_fulfillment_hours": 19.5,
    "inventory_mismatch_rate_percent": 6.2,
    "orders_missing_dispatch_cutoff_percent": 11,
    "pick_pack_staff": 18
  }
}
```

## 2. Manufacturing and quality control

**Use it when:** a production line has downtime, rework, inconsistent cycle times,
or growing work-in-progress.

Questions to investigate:
- Which production stage may constrain throughput?
- Is rework creating a second queue?
- Are changeovers or machine downtime interrupting flow?

Example request:

```json
{
  "process": "Analyze a small appliance assembly line from component receiving through assembly, quality inspection, and final packaging.",
  "data": {
    "units_per_shift": 420,
    "planned_shift_hours": 8,
    "unplanned_downtime_minutes": 74,
    "rework_rate_percent": 8.5,
    "inspection_queue_units": 63,
    "changeovers_per_week": 12
  }
}
```

## 3. IT support and incident management

**Use it when:** tickets accumulate, first responses are slow, or incidents are
reopened and escalated repeatedly.

Questions to investigate:
- Is triage or specialist assignment creating a queue?
- Are repeated incidents pointing to a missing knowledge-base fix?
- Is workload unevenly distributed across teams?

Example request:

```json
{
  "process": "Analyze the IT support workflow from ticket creation through triage, assignment, resolution, and user confirmation.",
  "data": {
    "tickets_per_day": 240,
    "open_backlog": 780,
    "median_first_response_minutes": 95,
    "reopened_ticket_percent": 14,
    "support_agents": 22,
    "specialist_escalation_percent": 28
  }
}
```

## 4. University admissions administration

**Use it when:** application verification, fee confirmation, counselling, or
document review creates queues near enrollment deadlines.

Questions to investigate:
- Which verification stage is delaying completed applications?
- Are incomplete submissions causing repeated manual work?
- Does demand peak beyond the available review capacity?

Example request:

```json
{
  "process": "Analyze the university admissions workflow from application submission through document verification, fee confirmation, counselling, and enrollment.",
  "data": {
    "applications_per_cycle": 12000,
    "review_staff": 16,
    "average_document_review_hours": 31,
    "incomplete_application_percent": 17,
    "daily_peak_submissions": 950,
    "enrollment_deadline_days_remaining": 12
  }
}
```

## 5. Software delivery and code review

**Use it when:** pull requests wait for review, CI failures cause repeated rework,
or releases are delayed by handoffs.

Questions to investigate:
- Is review capacity mismatched with incoming change volume?
- Are recurring CI failures generating avoidable retries?
- Are release approvals or environment provisioning creating queues?

Example request:

```json
{
  "process": "Analyze the software delivery workflow from issue selection through implementation, pull request review, CI validation, approval, and production release.",
  "data": {
    "pull_requests_per_week": 85,
    "median_review_wait_hours": 21,
    "ci_failure_rate_percent": 18,
    "average_review_rounds": 2.4,
    "release_frequency_per_month": 6,
    "engineers": 14
  }
}
```

## How to use these examples

1. Start Overdrive in zero-key demo mode with `LLM_PROVIDER=demo uvicorn app.main:app --reload` (or `make demo`).
   For a live AI model, configure your provider key in `.env` and run `uvicorn app.main:app --reload`.
2. Open the interactive workbench at `http://127.0.0.1:8000/` (or the OpenAPI UI at `http://127.0.0.1:8000/docs`).
3. Pick a preset or paste any process description and optional metrics JSON above, then click **3. Analyze Bottlenecks** (or execute `POST /analyze` in `/docs`).
4. Inspect the ranked bottlenecks and validate each claim against operational
   records before changing the process.

## Important limits

- Overdrive does not currently connect directly to ERP, CRM, ticketing, factory,
  university, or deployment systems. Supply the data in the request.
- The example numbers are fictional demonstration inputs, not benchmarks or
  claims about any real organization.
- Model-generated root causes and fixes are hypotheses. Confirm them with
  process owners and measurements.
- Confidence is not a calibrated probability, and ROI is not a financial
  forecast. Measure a baseline and compare outcomes after a controlled change.
- Do not include personal data, secrets, credentials, or confidential records in
  demonstration requests.
