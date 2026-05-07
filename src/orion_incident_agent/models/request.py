from datetime import datetime, timezone, timedelta
from typing import Literal
from pydantic import BaseModel, model_validator

Role = Literal["engineer", "product_owner", "dispatcher", "driver"]

_RETENTION_DAYS = 180


def _check_retention(start_time: str | None) -> None:
    if not start_time:
        return
    try:
        dt = datetime.fromisoformat(start_time).replace(tzinfo=timezone.utc)
    except ValueError:
        raise ValueError(f"Invalid start_time format: '{start_time}'. Use ISO 8601, e.g. '2026-03-17T00:00:00'.")
    cutoff = datetime.now(timezone.utc) - timedelta(days=_RETENTION_DAYS)
    if dt < cutoff:
        raise ValueError(
            f"start_time '{start_time}' exceeds the {_RETENTION_DAYS}-day CloudWatch retention policy. "
            f"Earliest queryable date is {cutoff.strftime('%Y-%m-%d')}."
        )


class QueryRequest(BaseModel):
    question: str
    deployment_code: str
    role: Role = "engineer"
    start_time: str | None = None
    end_time: str | None = None

    @model_validator(mode="after")
    def validate_retention(self) -> "QueryRequest":
        _check_retention(self.start_time)
        return self


class IncidentSummaryRequest(BaseModel):
    question: str | None = None
    deployment_code: str
    role: Role = "engineer"
    job_id: str | None = None
    time_range: str = "last_2_hours"
    start_time: str | None = None
    end_time: str | None = None

    @model_validator(mode="after")
    def validate_retention(self) -> "IncidentSummaryRequest":
        _check_retention(self.start_time)
        return self
