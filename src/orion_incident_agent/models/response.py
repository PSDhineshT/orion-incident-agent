from pydantic import BaseModel
from typing import Any, TYPE_CHECKING

if TYPE_CHECKING:
    from .request import Role

class LogEntry(BaseModel):
    timestamp: str
    level: str
    message: str
    context: dict[str, Any] = {}
    source: str

class CodeContext(BaseModel):
    file: str
    finding: str

class QueryResponse(BaseModel):
    answer: str
    root_cause: str | None = None
    evidence: list[LogEntry] = []
    code_context: CodeContext | None = None
    suggested_actions: list[str] = []
    unavailable_sources: list[str] = []

class TimelineEvent(BaseModel):
    time: str
    event: str
    source: str

class AffectedEntities(BaseModel):
    job_id: str | None = None
    driver: str | None = None
    deployment: str
    entities: list[str] = []

class SummaryHeader(BaseModel):
    title: str
    severity: str
    status: str
    affected: AffectedEntities

class RootCause(BaseModel):
    hypothesis: str
    confidence: str
    code_reference: CodeContext | None = None

class IncidentSummaryResponse(BaseModel):
    summary: SummaryHeader
    timeline: list[TimelineEvent]
    root_cause: RootCause
    suggested_actions: list[str]
    evidence_sources: list[str]
    generated_at: str
    unavailable_sources: list[str] = []


def filter_query_response(response: dict, role: str) -> dict:
    """Return only the fields appropriate for the given role."""
    if role == "engineer":
        return response

    # product_owner: answer, root_cause, suggested_actions, unavailable_sources — no raw evidence or code
    if role == "product_owner":
        return {
            "answer": response.get("answer"),
            "root_cause": response.get("root_cause"),
            "suggested_actions": response.get("suggested_actions", []),
            "unavailable_sources": response.get("unavailable_sources", []),
        }

    # dispatcher: answer, root_cause, suggested_actions — brief, no evidence, no code
    if role == "dispatcher":
        return {
            "answer": response.get("answer"),
            "root_cause": response.get("root_cause"),
            "suggested_actions": response.get("suggested_actions", []),
        }

    # driver: answer and suggested_actions only
    if role == "driver":
        return {
            "answer": response.get("answer"),
            "suggested_actions": response.get("suggested_actions", []),
        }

    return response


def filter_summary_response(response: dict, role: str) -> dict:
    """Return only the fields appropriate for the given role."""
    if role == "engineer":
        return response

    summary = response.get("summary", {})
    affected = summary.get("affected", {})

    # product_owner: full summary header, timeline, root_cause (no code ref), suggested_actions
    if role == "product_owner":
        root_cause = response.get("root_cause", {})
        return {
            "summary": {
                "title": summary.get("title"),
                "severity": summary.get("severity"),
                "status": summary.get("status"),
                "affected": affected,
            },
            "timeline": response.get("timeline", []),
            "root_cause": {
                "hypothesis": root_cause.get("hypothesis"),
                "confidence": root_cause.get("confidence"),
            },
            "suggested_actions": response.get("suggested_actions", []),
            "generated_at": response.get("generated_at"),
        }

    # dispatcher: severity, status, affected, root_cause hypothesis, suggested_actions — no timeline
    if role == "dispatcher":
        root_cause = response.get("root_cause", {})
        return {
            "severity": summary.get("severity"),
            "status": summary.get("status"),
            "affected": affected,
            "root_cause": root_cause.get("hypothesis"),
            "suggested_actions": response.get("suggested_actions", []),
        }

    # driver: plain answer from title + suggested_actions
    if role == "driver":
        return {
            "situation": summary.get("title"),
            "suggested_actions": response.get("suggested_actions", []),
        }

    return response
