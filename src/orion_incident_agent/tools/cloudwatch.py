import json
import time
from datetime import datetime, timezone
import boto3
import botocore.exceptions
from ..config import settings

_TIME_RANGE_SECONDS = {
    "last_1_hour": 3600,
    "last_2_hours": 7200,
    "last_24_hours": 86400,
}
_DEFAULT_LIMIT = 50


def _ms_to_iso(ms: int | str) -> str:
    try:
        return datetime.fromtimestamp(int(ms) / 1000, tz=timezone.utc).isoformat()
    except (ValueError, TypeError, OSError):
        return str(ms)


def _make_session() -> boto3.Session:
    return (
        boto3.Session(profile_name=settings.cloudwatch_aws_profile)
        if settings.cloudwatch_aws_profile
        else boto3.Session()
    )


def list_cloudwatch_log_groups(prefix: str = "") -> list[str]:
    session = _make_session()
    client = session.client("logs", region_name=settings.aws_region)
    try:
        kwargs = {"limit": 50}
        if prefix:
            kwargs["logGroupNamePrefix"] = prefix
        response = client.describe_log_groups(**kwargs)
        return [g["logGroupName"] for g in response.get("logGroups", [])]
    except (botocore.exceptions.ClientError, botocore.exceptions.BotoCoreError) as e:
        raise RuntimeError("cloudwatch_unavailable") from e


def query_cloudwatch(log_group: str, filter_pattern: str, time_range: str, deployment: str) -> list[dict]:
    now_ms = int(time.time() * 1000)
    seconds = _TIME_RANGE_SECONDS.get(time_range, 7200)
    start_ms = now_ms - (seconds * 1000)
    session = _make_session()
    client = session.client("logs", region_name=settings.aws_region)
    try:
        response = client.filter_log_events(
            logGroupName=log_group,
            filterPattern=filter_pattern,
            startTime=start_ms,
            endTime=now_ms,
            limit=_DEFAULT_LIMIT,
        )
        return [_normalise_cw_log(event, deployment) for event in response.get("events", [])]
    except (botocore.exceptions.ClientError, botocore.exceptions.BotoCoreError) as e:
        raise RuntimeError("cloudwatch_unavailable") from e


def _normalise_cw_log(event: dict, deployment: str) -> dict:
    raw_message = event.get("message", "")
    try:
        parsed = json.loads(raw_message)
    except (json.JSONDecodeError, TypeError):
        parsed = {"raw": raw_message}
    return {
        "timestamp": _ms_to_iso(event.get("timestamp", 0)),
        "level": parsed.get("level", "info"),
        "message": parsed.get("message", raw_message),
        "context": {**parsed, "deployment_code": deployment},
        "source": "cloudwatch",
    }
