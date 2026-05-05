import json
import time
import boto3
from ..config import settings

_TIME_RANGE_SECONDS = {
    "last_1_hour": 3600,
    "last_2_hours": 7200,
    "last_24_hours": 86400,
}

def query_cloudwatch(log_group: str, filter_pattern: str, time_range: str, deployment: str) -> list[dict]:
    now_ms = int(time.time() * 1000)
    seconds = _TIME_RANGE_SECONDS.get(time_range, 7200)
    start_ms = now_ms - (seconds * 1000)
    client = boto3.client("logs", region_name=settings.aws_region)
    try:
        response = client.filter_log_events(
            logGroupName=log_group,
            filterPattern=filter_pattern,
            startTime=start_ms,
            endTime=now_ms,
            limit=50,
        )
        return [_normalise_cw_log(event, deployment) for event in response.get("events", [])]
    except Exception:
        raise RuntimeError("cloudwatch_unavailable")

def _normalise_cw_log(event: dict, deployment: str) -> dict:
    raw_message = event.get("message", "")
    try:
        parsed = json.loads(raw_message)
    except (json.JSONDecodeError, TypeError):
        parsed = {"raw": raw_message}
    return {
        "timestamp": str(event.get("timestamp", "")),
        "level": parsed.get("level", "info"),
        "message": parsed.get("message", raw_message),
        "context": {**parsed, "deployment_code": deployment},
        "source": "cloudwatch",
    }
