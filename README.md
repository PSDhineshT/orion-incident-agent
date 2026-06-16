# Orion Incident Agent

FastAPI service that answers natural language questions about production incidents by querying CloudWatch (filter and Logs Insights), Datadog, and Kibana — with live PHP codebase lookup for root cause analysis.

> **Demo mode:** No auth required. All endpoints are open.

## Setup

```bash
cp .env.example .env
# fill in credentials in .env (see Configuration below)
pip install -e ".[dev]"
```

## Configuration

Key `.env` settings:

| Variable | Description | Default |
|---|---|---|
| `USE_BEDROCK` | Use AWS Bedrock instead of direct Anthropic API | `false` |
| `AWS_BEDROCK_REGION` | Bedrock region | `us-west-2` |
| `CLAUDE_MODEL` | Model ID or Bedrock inference profile ARN | `claude-opus-4-7` |
| `AWS_REGION` | CloudWatch region | `us-west-2` |
| `CLOUDWATCH_AWS_PROFILE` | AWS SSO profile for CloudWatch access | `` |
| `ENABLE_DATADOG` | Enable Datadog tool calls | `true` |
| `ENABLE_CLOUDWATCH` | Enable CloudWatch tool calls | `true` |
| `ENABLE_KIBANA` | Enable Kibana tool calls | `true` |
| `MAX_TOOL_TURNS` | Max tool call iterations per request | `15` |

## Run

Two separate AWS SSO profiles are used — one for Bedrock (Claude), one for CloudWatch:

```bash
# Authenticate both profiles
aws sso login --profile aws-bedrock
aws sso login --profile "pltsci-legacy-main:Reader"
```

Start the server with the Bedrock profile active (CloudWatch profile is set in `.env`):

```bash
AWS_PROFILE="aws-bedrock" uvicorn orion_incident_agent.main:app --port 8001
```

## Test

```bash
pytest -v
```

## Endpoints

- `POST /query` — free-form Q&A about a job or incident
- `POST /incident-summary` — structured incident report with timeline, root cause, recurrence analysis, and driver impact
- `GET /health` — health check

### `/query`

```json
{
  "question": "Are there any 409 errors on kage right now?",
  "deployment_code": "kage",
  "role": "engineer",
  "start_time": "2026-04-22T00:00:00",
  "end_time": "2026-04-22T23:59:59"
}
```

Response fields: `answer`, `root_cause`, `evidence`, `code_context`, `suggested_actions`, `unavailable_sources`

### `/incident-summary`

```json
{
  "question": "Summarise all activity for job: 14491362",
  "deployment_code": "cre",
  "role": "dispatcher",
  "job_id": "14491362",
  "start_time": "2026-04-22T00:00:00",
  "end_time": "2026-05-05T23:59:59"
}
```

Response fields: `summary`, `timeline`, `root_cause`, `recurrence`, `driver_impact`, `suggested_actions`, `evidence_sources`, `generated_at`, `unavailable_sources`

## Role-Based Responses

Pass `"role"` in the request body to get a view tailored to the audience. Defaults to `engineer`.

| Role | What you get |
|---|---|
| `engineer` | Full response — evidence, code references, timeline, recurrence, driver impact |
| `product_owner` | Summary, timeline, root cause (no code ref), recurrence, driver impact, suggested actions |
| `dispatcher` | Severity, status, affected entities, root cause, driver impact, recurrence note, suggested actions |
| `driver` | Situation, impact summary, suggested actions only |

## Tools

The agent has access to these tools (disabled sources are hidden from Claude entirely):

| Tool | When Claude uses it |
|---|---|
| `list_cloudwatch_log_groups` | Always called first to discover available log groups |
| `query_cloudwatch` | Plain-text keyword search in CloudWatch log events |
| `query_cloudwatch_insights` | Logs Insights queries filtering nested JSON fields (e.g. `context.request.decoded_path`, `context.response.body.message`) |
| `query_incident_history` | Searches last 30 days for the same exception pattern — populates the `recurrence` block |
| `query_datadog` | PHP exceptions, job lifecycle events, application errors, queue metrics |
| `query_kibana` | HTTP layer — 4xx/5xx error rates and request path analysis |
| `search_codebase` | Find exception class or log message in the PHP codebase |
| `read_codebase_file` | Read a specific PHP file for root cause analysis |

CloudWatch log groups follow the pattern `pltsci-orion-<service>-group-<deployment>`:

| Log group | Contents |
|---|---|
| `pltsci-orion-public-api-laravel-requests-group-{deployment}` | Full HTTP request + response logs incl. `response.body.message` |
| `pltsci-orion-workers-laravel-cli-group-{deployment}` | Queue worker logs |
| `pltsci-orion-public-api-laravel-app-group-{deployment}` | PHP application logs |
| `pltsci-orion-public-api-devices-error-log-group-{deployment}` | Device error telemetry |

## What Makes This Different

### Incident Fingerprinting (`recurrence`)
After identifying an exception, the agent automatically re-queries the last 30 days to check if the pattern has happened before. Instead of treating every incident as a one-off, you get:
```json
{
  "is_recurring": true,
  "occurrence_count": 47,
  "first_seen": "2026-03-01T10:00:00Z",
  "last_seen": "2026-04-23T12:48:00Z",
  "pattern_note": "This exception has occurred 47 times in the last 30 days — this is NOT a one-off."
}
```

### Driver Impact Quantification (`driver_impact`)
Instead of a generic severity label, the agent calculates real business impact from the timeline:
```json
{
  "blocked_duration_minutes": 47,
  "error_count": 16,
  "affected_steps": ["51087411"],
  "summary": "Driver BUJAMA was blocked for 47 minutes due to 16 failed TMS update attempts on completed step 51087411."
}
```

### Accurate 409 Attribution
The agent reads `context.response.body.message` directly from the logs to identify the exact exception — it never guesses from the endpoint shape alone. Multiple exceptions share HTTP 409 (`CompletedStepCannotBeModifiedException`, `ExistingActiveJobLogicException`, `DeviceOutOfSyncLogicException`, etc.).

### API Caller Attribution
The agent knows which endpoints are driver-side vs TMS/dispatcher-side. A URL containing a driver ID does not mean the driver made the call — `PUT api/drivers/{id}/jobs/{job_id}` is always TMS-owned.
