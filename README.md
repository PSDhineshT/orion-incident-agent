# Orion Incident Agent

FastAPI service that answers natural language questions about production incidents by querying Datadog, CloudWatch, and Kibana — with live PHP codebase lookup for root cause analysis.

> **Demo mode:** No auth required. All endpoints are open. See Future Work for JWT auth plans.

## Setup

```bash
cp .env.example .env
# fill in API keys in .env
pip install -e ".[dev]"
```

## Run

The service uses AWS Bedrock (SSO) for Claude and CloudWatch. Authenticate first:

```bash
aws sso login --profile "pltsci-legacy-main:Reader"
```

Then start with the profile set so boto3 picks it up for both Bedrock and CloudWatch:

```bash
AWS_PROFILE="pltsci-legacy-main:Reader" uvicorn orion_incident_agent.main:app --reload
```

## Test

```bash
pytest -v
```

## Demo

```bash
DEPLOYMENT=werner JOB_ID=JOB-8821 ./demo.sh
```

## Endpoints

- `POST /query` — free-form Q&A
- `POST /incident-summary` — structured incident report
- `GET /health` — health check

## Future Work

- JWT auth middleware with role-based access (support_engineer / product_owner / driver_customer)
- Slack bot adapter
- Web UI with timeline visualisation
- Proactive alerting
