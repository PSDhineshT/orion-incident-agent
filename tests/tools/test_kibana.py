import pytest
import respx
import httpx
from orion_incident_agent.tools.kibana import query_kibana

KIBANA_RESPONSE = {
    "hits": {
        "hits": [
            {
                "_source": {
                    "@timestamp": "2026-05-05T14:00:00Z",
                    "level": "error",
                    "message": "500 on POST /api/v1/jobs",
                    "context": {"request": {"decoded_path": "jobs"}},
                }
            }
        ]
    }
}

@respx.mock
def test_query_kibana_returns_normalised_entries(monkeypatch):
    monkeypatch.setattr("orion_incident_agent.tools.kibana.settings.kibana_url", "https://kibana.test")
    monkeypatch.setattr("orion_incident_agent.tools.kibana.settings.kibana_api_key", "test-key")

    respx.post("https://kibana.test/api/console/proxy").mock(
        return_value=httpx.Response(200, json=KIBANA_RESPONSE)
    )

    results = query_kibana("context.request.decoded_path:jobs", "last_2_hours", "werner")
    assert len(results) == 1
    assert results[0]["source"] == "kibana"
    assert results[0]["context"]["deployment_code"] == "werner"

@respx.mock
def test_query_kibana_raises_on_http_error(monkeypatch):
    monkeypatch.setattr("orion_incident_agent.tools.kibana.settings.kibana_url", "https://kibana.test")
    monkeypatch.setattr("orion_incident_agent.tools.kibana.settings.kibana_api_key", "test-key")

    respx.post("https://kibana.test/api/console/proxy").mock(
        return_value=httpx.Response(503)
    )

    with pytest.raises(RuntimeError, match="kibana_unavailable"):
        query_kibana("jobs", "last_2_hours", "werner")

@respx.mock
def test_query_kibana_scopes_deployment_in_query(monkeypatch):
    monkeypatch.setattr("orion_incident_agent.tools.kibana.settings.kibana_url", "https://kibana.test")
    monkeypatch.setattr("orion_incident_agent.tools.kibana.settings.kibana_api_key", "test-key")

    captured = {}
    def capture(request, route):
        import json
        captured["body"] = json.loads(request.content)
        return httpx.Response(200, json={"hits": {"hits": []}})

    respx.post("https://kibana.test/api/console/proxy").mock(side_effect=capture)

    query_kibana("context.request.decoded_path:jobs", "last_2_hours", "werner")
    query_str = captured["body"]["query"]["bool"]["must"][0]["query_string"]["query"]
    assert "@environment:werner" in query_str
    assert "context.request.decoded_path:jobs" in query_str
