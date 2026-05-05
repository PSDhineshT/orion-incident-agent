# Orion Incident Agent

FastAPI service that answers natural language questions about production incidents by querying CloudWatch (filter and Logs Insights), Datadog, and Kibana — with live PHP codebase lookup for root cause analysis.

> **Demo mode:** No auth required. All endpoints are open. See Future Work for JWT auth plans.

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

## Run

Two separate AWS SSO profiles are used — one for Bedrock (Claude), one for CloudWatch:

```bash
# Authenticate both profiles
aws sso login --profile aws-bedrock
aws sso login --profile "pltsci-legacy-main:Reader"
```

Start the server with the Bedrock profile active (CloudWatch profile is set in `.env`):

```bash
AWS_PROFILE="aws-bedrock" uvicorn orion_incident_agent.main:app --reload
```

## Test

```bash
pytest -v
```

## Demo

```bash
BASE_URL=http://localhost:8001 DEPLOYMENT=kage JOB_ID="trip::57679950::61532631" ./demo.sh
```

## Endpoints

- `POST /query` — free-form Q&A about a job or incident
- `POST /incident-summary` — structured incident report with timeline and root cause
- `GET /health` — health check

**Request body:**
```json
{
  "question": "What steps were completed for job trip::57679950::61532631?",
  "deployment_code": "kage"
}
```

## Tools

The agent has access to these tools (disabled sources are hidden from Claude entirely):

| Tool | When Claude uses it |
|---|---|
| `list_cloudwatch_log_groups` | Always called first to discover available log groups |
| `query_cloudwatch` | Plain-text keyword search in CloudWatch log events |
| `query_cloudwatch_insights` | Logs Insights queries filtering nested JSON fields (e.g. `context.request.decoded_path`) — use for request path lookups |
| `query_datadog` | PHP exceptions, job lifecycle events, application errors |
| `query_kibana` | HTTP layer — 4xx/5xx errors and request paths |
| `search_codebase` | Find exception class or log message in the PHP codebase |
| `read_codebase_file` | Read a specific PHP file for root cause analysis |

CloudWatch log groups follow the pattern `pltsci-orion-<service>-group-<deployment>`, e.g. `pltsci-orion-public-api-laravel-requests-group-kage`.

## Future Work

- JWT auth middleware with role-based access (support_engineer / product_owner / driver_customer)
- Slack bot adapter
- Web UI with timeline visualisation
- Proactive alerting
