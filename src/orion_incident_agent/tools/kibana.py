import httpx
from ..config import settings

_TIME_RANGE_GTE = {
    "last_1_hour": "now-1h",
    "last_2_hours": "now-2h",
    "last_24_hours": "now-24h",
}

def query_kibana(query: str, time_range: str, deployment: str) -> list[dict]:
    scoped_query = f"({query}) AND @environment:{deployment}"
    gte = _TIME_RANGE_GTE.get(time_range, "now-2h")
    try:
        response = httpx.post(
            f"{settings.kibana_url}/api/console/proxy",
            headers={
                "kbn-xsrf": "true",
                "Authorization": f"ApiKey {settings.kibana_api_key}",
            },
            params={"path": "/_search", "method": "GET"},
            json={
                "query": {
                    "bool": {
                        "must": [{"query_string": {"query": scoped_query}}],
                        "filter": [{"range": {"@timestamp": {"gte": gte, "lte": "now"}}}],
                    }
                },
                "size": 50,
                "sort": [{"@timestamp": {"order": "desc"}}],
            },
            timeout=10,
        )
        response.raise_for_status()
        hits = response.json().get("hits", {}).get("hits", [])
        return [_normalise_kibana_log(h, deployment) for h in hits]
    except httpx.HTTPError as e:
        raise RuntimeError("kibana_unavailable") from e

def _normalise_kibana_log(hit: dict, deployment: str) -> dict:
    src = hit.get("_source", {})
    ctx = src.get("context", {})
    return {
        "timestamp": src.get("@timestamp", ""),
        "level": src.get("level", "info"),
        "message": src.get("message", ""),
        "context": {**ctx, "deployment_code": deployment},
        "source": "kibana",
    }
