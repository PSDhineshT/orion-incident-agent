from orion_incident_agent.models.request import QueryRequest, IncidentSummaryRequest
from orion_incident_agent.models.response import (
    QueryResponse, IncidentSummaryResponse, LogEntry, SummaryHeader, AffectedEntities, RootCause, TimelineEvent
)

def test_query_request_requires_question_and_deployment():
    req = QueryRequest(question="Why is job JOB-1 stuck?", deployment_code="werner")
    assert req.question == "Why is job JOB-1 stuck?"
    assert req.deployment_code == "werner"

def test_incident_summary_request_defaults():
    req = IncidentSummaryRequest(deployment_code="werner")
    assert req.job_id is None
    assert req.time_range == "last_2_hours"

def test_query_response_defaults():
    resp = QueryResponse(answer="Job is stuck due to geocoder failure.")
    assert resp.evidence == []
    assert resp.suggested_actions == []
    assert resp.unavailable_sources == []

def test_log_entry_has_required_fields():
    entry = LogEntry(
        timestamp="2026-05-05T14:00:00Z",
        level="error",
        message="GeocoderTimeoutException",
        context={"job_id": "JOB-8821"},
        source="cloudwatch",
    )
    assert entry.source == "cloudwatch"
