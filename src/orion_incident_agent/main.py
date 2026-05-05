from fastapi import FastAPI
from .context import make_demo_context
from .models.request import QueryRequest, IncidentSummaryRequest
from .models.response import QueryResponse, IncidentSummaryResponse
from .agent.claude_client import run_agent

app = FastAPI(title="Orion Incident Agent")

@app.get("/health")
def health():
    return {"status": "ok"}

@app.post("/query", response_model=QueryResponse)
def query(body: QueryRequest):
    context = make_demo_context(body.deployment_code)
    result = run_agent(
        question=f"Deployment: {body.deployment_code}\n\nQuestion: {body.question}",
        context=context,
        summary_mode=False,
    )
    return QueryResponse(**result)

@app.post("/incident-summary", response_model=IncidentSummaryResponse)
def incident_summary(body: IncidentSummaryRequest):
    context = make_demo_context(body.deployment_code)
    question = f"Deployment: {body.deployment_code}\nTime range: {body.time_range}"
    if body.job_id:
        question += f"\nJob ID: {body.job_id}"
    question += "\n\nGenerate a full incident summary."
    result = run_agent(question=question, context=context, summary_mode=True)
    return IncidentSummaryResponse(**result)
