import re
from fastapi import FastAPI
from .context import make_demo_context
from .models.request import QueryRequest, IncidentSummaryRequest
from .models.response import QueryResponse, IncidentSummaryResponse
from .agent.claude_client import run_agent

app = FastAPI(title="Orion Incident Agent")

# Matches job IDs like trip::57679950::61532631 anywhere in the question text.
_JOB_ID_RE = re.compile(r"(trip::[0-9]+::[0-9]+)")


def _insights_hint(question: str, deployment_code: str, start_time: str | None, end_time: str | None) -> str:
    """Append a ready-made Logs Insights query hint when a job ID is found in the question."""
    match = _JOB_ID_RE.search(question)
    if not match:
        return question
    job_id = match.group(1)
    log_group = f"pltsci-orion-public-api-laravel-requests-group-{deployment_code}"
    hint = (
        f"\nTo find HTTP request logs for this job use CloudWatch Logs Insights with:\n"
        f"  log group: {log_group}\n"
        f"  query: fields @timestamp, context.request.method, context.request.decoded_path"
        f" | filter context.request.decoded_path like /{job_id}/"
        f" | sort @timestamp desc | limit 200"
    )
    if start_time:
        hint += f"\n  start_time: {start_time}"
    if end_time:
        hint += f"\n  end_time: {end_time}"
    return question + hint

@app.get("/health")
def health():
    return {"status": "ok"}

@app.post("/query", response_model=QueryResponse)
def query(body: QueryRequest):
    context = make_demo_context(body.deployment_code)
    question = body.question
    if body.start_time:
        question += f"\nSearch from {body.start_time} to {body.end_time or 'now'}."
    question = _insights_hint(question, body.deployment_code, body.start_time, body.end_time)
    result = run_agent(question=question, context=context, summary_mode=False)
    return QueryResponse(**result)

@app.post("/incident-summary", response_model=IncidentSummaryResponse)
def incident_summary(body: IncidentSummaryRequest):
    context = make_demo_context(body.deployment_code)
    # Start with the user's free-form question if provided, otherwise build from fields
    if body.question:
        question = body.question
    elif body.start_time:
        question = f"Time range: {body.start_time} to {body.end_time or 'now'}"
    else:
        question = f"Time range: {body.time_range}"
    if body.job_id and body.job_id not in question:
        question += f"\nJob ID: {body.job_id}"
    if body.start_time and body.start_time not in question:
        question += f"\nSearch from {body.start_time} to {body.end_time or 'now'}."
    question += "\n\nGenerate a full incident summary."
    question = _insights_hint(question, body.deployment_code, body.start_time, body.end_time)
    result = run_agent(question=question, context=context, summary_mode=True)
    return IncidentSummaryResponse(**result)
