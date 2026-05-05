import httpx
from ..config import settings

_TIME_RANGE_SECONDS = {
    "last_1_hour": 3600,
    "last_2_hours": 7200,
    "last_24_hours": 86400,
}

def query_datadog(query: str, time_range: str, deployment: str, level: str = "error") -> list[dict]:
    seconds = _TIME_RANGE_SECONDS.get(time_range, 7200)
    scoped_query = f"{query} deployment:{deployment} level:{level}"
    try:
        response = httpx.post(
            f"https://api.{settings.datadog_site}/api/v2/logs/events/search",
            headers={
                "DD-API-KEY": settings.datadog_api_key,
                "DD-APPLICATION-KEY": settings.datadog_app_key,
            },
            json={
                "filter": {
                    "query": scoped_query,
                    "from": f"now-{seconds}s",
                    "to": "now",
                },
                "page": {"limit": 50},
            },
            timeout=10,
        )
        response.raise_for_status()
        return [_normalise_dd_log(entry, deployment) for entry in response.json().get("data", [])]
    except httpx.HTTPError:
        raise RuntimeError("datadog_unavailable")

def _normalise_dd_log(entry: dict, deployment: str) -> dict:
    attrs = entry.get("attributes", {})
    return {
        "timestamp": attrs.get("timestamp", ""),
        "level": attrs.get("level", attrs.get("status", "info")),
        "message": attrs.get("message", ""),
        "context": {**attrs.get("attributes", {}), "deployment_code": deployment},
        "source": "datadog",
    }
