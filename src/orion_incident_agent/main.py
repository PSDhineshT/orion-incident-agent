import re
from fastapi import FastAPI
from .context import make_demo_context
from .models.request import QueryRequest, IncidentSummaryRequest
from .models.response import QueryResponse, IncidentSummaryResponse, filter_query_response, filter_summary_response
from .agent.claude_client import run_agent

app = FastAPI(title="Orion Incident Agent")

# Matches trip::X::Y or plain numeric job IDs like 14491362
_JOB_ID_TRIP_RE = re.compile(r"(trip::[0-9]+::[0-9]+)")
_JOB_ID_PLAIN_RE = re.compile(r"\bjob[:\s#]*([0-9]{6,})\b", re.IGNORECASE)


def _insights_hint(question: str, deployment_code: str, start_time: str | None, end_time: str | None) -> str:
    """Append a ready-made Logs Insights query hint when a job ID is found in the question."""
    trip_match = _JOB_ID_TRIP_RE.search(question)
    plain_match = _JOB_ID_PLAIN_RE.search(question)

    if trip_match:
        filter_expr = f"context.request.decoded_path like /{trip_match.group(1)}/"
    elif plain_match:
        filter_expr = f"context.request.decoded_path like /{plain_match.group(1)}/"
    else:
        return question

    log_group = f"pltsci-orion-public-api-laravel-requests-group-{deployment_code}"
    time_params = ""
    if start_time:
        time_params += f"\n  start_time: {start_time}"
    if end_time:
        time_params += f"\n  end_time: {end_time}"

    hint = (
        f"\n\nMANDATORY FIRST STEP: Before any other tool call, run query_cloudwatch_insights with:\n"
        f"  log_group: {log_group}\n"
        f"  query_string: fields @timestamp, context.request.method, context.request.decoded_path,"
        f" context.response.status, context.response.body.message"
        f" | filter {filter_expr}"
        f" | sort @timestamp asc | limit 200"
        f"{time_params}\n"
        f"This is the ONLY reliable way to find all activity for this job. Do NOT use generic queries."
    )
    return question + hint

@app.get("/health")
def health():
    return {"status": "ok"}

@app.post("/query")
def query(body: QueryRequest):
    context = make_demo_context(body.deployment_code)
    question = body.question
    if body.start_time:
        question += f"\nSearch from {body.start_time} to {body.end_time or 'now'}."
    question = _insights_hint(question, body.deployment_code, body.start_time, body.end_time)
    result = run_agent(question=question, context=context, summary_mode=False)
    return filter_query_response(result, body.role)

@app.post("/incident-summary")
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
    question += f"\nDeployment: {body.deployment_code}. Only query log groups ending in '-{body.deployment_code}'."
    question += "\n\nGenerate a full incident summary."
    question = _insights_hint(question, body.deployment_code, body.start_time, body.end_time)
    result = run_agent(question=question, context=context, summary_mode=True)
    return filter_summary_response(result, body.role)
