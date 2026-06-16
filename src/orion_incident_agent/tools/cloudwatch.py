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


def _resolve_time_range(
    time_range: str,
    start_time: str | None,
    end_time: str | None,
) -> tuple[int, int]:
    """Return (start_ms, end_ms). ISO strings take priority over time_range presets."""
    if start_time:
        start_ms = int(datetime.fromisoformat(start_time).replace(tzinfo=timezone.utc).timestamp() * 1000)
        end_ms = (
            int(datetime.fromisoformat(end_time).replace(tzinfo=timezone.utc).timestamp() * 1000)
            if end_time
            else int(time.time() * 1000)
        )
    else:
        now_ms = int(time.time() * 1000)
        seconds = _TIME_RANGE_SECONDS.get(time_range, 7200)
        start_ms = now_ms - (seconds * 1000)
        end_ms = now_ms
    return start_ms, end_ms


def query_cloudwatch(
    log_group: str,
    filter_pattern: str,
    deployment: str,
    time_range: str = "last_2_hours",
    start_time: str | None = None,
    end_time: str | None = None,
) -> list[dict]:
    start_ms, end_ms = _resolve_time_range(time_range, start_time, end_time)
    session = _make_session()
    client = session.client("logs", region_name=settings.aws_region)
    try:
        response = client.filter_log_events(
            logGroupName=log_group,
            filterPattern=filter_pattern,
            startTime=start_ms,
            endTime=end_ms,
            limit=_DEFAULT_LIMIT,
        )
        return [_normalise_cw_log(event, deployment) for event in response.get("events", [])]
    except (botocore.exceptions.ClientError, botocore.exceptions.BotoCoreError) as e:
        raise RuntimeError("cloudwatch_unavailable") from e


def query_cloudwatch_insights(
    log_group: str,
    query_string: str,
    deployment: str,
    start_time: str | None = None,
    end_time: str | None = None,
    time_range: str = "last_2_hours",
) -> list[dict]:
    start_ms, end_ms = _resolve_time_range(time_range, start_time, end_time)
    session = _make_session()
    client = session.client("logs", region_name=settings.aws_region)
    try:
        response = client.start_query(
            logGroupName=log_group,
            startTime=start_ms // 1000,
            endTime=end_ms // 1000,
            queryString=query_string,
            limit=50,
        )
        query_id = response["queryId"]
        for _ in range(30):
            time.sleep(2)
            result = client.get_query_results(queryId=query_id)
            if result["status"] in ("Complete", "Failed", "Cancelled", "Timeout"):
                break
        if result["status"] != "Complete":
            raise RuntimeError(f"cloudwatch_insights_query_{result['status'].lower()}")
        rows = []
        for record in result.get("results", []):
            row = {f["field"]: f["value"] for f in record if f["field"] not in ("@message", "@ptr")}
            raw_message = next((f["value"] for f in record if f["field"] == "@message"), "")
            # Truncate raw message to avoid flooding context window with full request/response bodies
            truncated = raw_message[:500] if len(raw_message) > 500 else raw_message
            rows.append({
                "timestamp": row.get("@timestamp", ""),
                "level": row.get("level", "info"),
                "message": truncated,
                "context": {**row, "deployment_code": deployment},
                "source": "cloudwatch_insights",
            })
        return rows
    except (botocore.exceptions.ClientError, botocore.exceptions.BotoCoreError) as e:
        raise RuntimeError("cloudwatch_unavailable") from e


def query_incident_history(
    exception_pattern: str,
    deployment: str,
    log_group: str,
    lookback_days: int = 30,
) -> dict:
    """Search the last `lookback_days` for the same exception pattern and return a recurrence summary."""
    end_ms = int(time.time() * 1000)
    start_ms = end_ms - (lookback_days * 86400 * 1000)
    session = _make_session()
    client = session.client("logs", region_name=settings.aws_region)
    try:
        query_string = (
            f"fields @timestamp, context.request.decoded_path, context.response.body.message, "
            f"context.request.method"
            f" | filter context.response.body.message like /{exception_pattern}/"
            f" | sort @timestamp asc | limit 1000"
        )
        response = client.start_query(
            logGroupName=log_group,
            startTime=start_ms // 1000,
            endTime=end_ms // 1000,
            queryString=query_string,
            limit=1000,
        )
        query_id = response["queryId"]
        for _ in range(30):
            time.sleep(2)
            result = client.get_query_results(queryId=query_id)
            if result["status"] in ("Complete", "Failed", "Cancelled", "Timeout"):
                break
        if result["status"] != "Complete":
            raise RuntimeError(f"cloudwatch_insights_query_{result['status'].lower()}")

        records = result.get("results", [])
        if not records:
            return {"occurrence_count": 0, "first_seen": None, "last_seen": None, "affected_paths": [], "lookback_days": lookback_days}

        # Collect unique decoded paths and timestamps
        paths: dict[str, int] = {}
        timestamps = []
        for record in records:
            row = {f["field"]: f["value"] for f in record}
            ts = row.get("@timestamp", "")
            path = row.get("context.request.decoded_path", "unknown")
            if ts:
                timestamps.append(ts)
            paths[path] = paths.get(path, 0) + 1

        timestamps.sort()
        top_paths = sorted(paths.items(), key=lambda x: x[1], reverse=True)[:5]

        return {
            "occurrence_count": len(records),
            "first_seen": timestamps[0] if timestamps else None,
            "last_seen": timestamps[-1] if timestamps else None,
            "lookback_days": lookback_days,
            "top_affected_paths": [{"path": p, "count": c} for p, c in top_paths],
        }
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
