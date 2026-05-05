from pydantic import BaseModel
from typing import Any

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
