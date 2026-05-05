from pydantic import BaseModel

class QueryRequest(BaseModel):
    question: str
    deployment_code: str

class IncidentSummaryRequest(BaseModel):
    deployment_code: str
    job_id: str | None = None
    time_range: str = "last_2_hours"
