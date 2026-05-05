import os
import pytest
import respx
import httpx
from unittest.mock import patch

_BASE_ENV = {
    "ANTHROPIC_API_KEY": "test-key",
    "DATADOG_API_KEY": "dd-key",
    "DATADOG_APP_KEY": "dd-app-key",
    "KIBANA_URL": "https://kibana.test",
    "KIBANA_API_KEY": "kb-key",
}

DD_RESPONSE = {
    "data": [
        {
            "attributes": {
                "timestamp": "2026-05-05T14:00:00Z",
                "level": "error",
                "message": "GeocoderTimeoutException",
                "attributes": {"job_id": "JOB-8821"},
            }
        }
    ]
}

@respx.mock
def test_query_datadog_returns_normalised_entries(monkeypatch):
    with patch.dict(os.environ, _BASE_ENV):
        from importlib import reload
        import orion_incident_agent.config as cfg
        reload(cfg)
        from orion_incident_agent.tools import datadog
        reload(datadog)

        respx.post("https://api.datadoghq.com/api/v2/logs/events/search").mock(
            return_value=httpx.Response(200, json=DD_RESPONSE)
        )

        results = datadog.query_datadog("job_id:JOB-8821", "last_2_hours", "werner")
        assert len(results) == 1
        assert results[0]["source"] == "datadog"
        assert results[0]["message"] == "GeocoderTimeoutException"
        assert results[0]["context"]["deployment_code"] == "werner"

@respx.mock
def test_query_datadog_raises_on_http_error(monkeypatch):
    with patch.dict(os.environ, _BASE_ENV):
        from importlib import reload
        import orion_incident_agent.config as cfg
        reload(cfg)
        from orion_incident_agent.tools import datadog
        reload(datadog)

        respx.post("https://api.datadoghq.com/api/v2/logs/events/search").mock(
            return_value=httpx.Response(500)
        )

        with pytest.raises(RuntimeError, match="datadog_unavailable"):
            datadog.query_datadog("job_id:JOB-8821", "last_2_hours", "werner")

def test_query_scopes_deployment_in_query(monkeypatch, respx_mock):
    with patch.dict(os.environ, _BASE_ENV):
        from importlib import reload
        import orion_incident_agent.config as cfg
        reload(cfg)
        from orion_incident_agent.tools import datadog
        reload(datadog)

        captured = {}
        def capture(request, route):
            import json
            captured["body"] = json.loads(request.content)
            return httpx.Response(200, json={"data": []})

        respx_mock.post("https://api.datadoghq.com/api/v2/logs/events/search").mock(side_effect=capture)

        datadog.query_datadog("job_id:JOB-8821", "last_2_hours", "werner")
        assert "deployment:werner" in captured["body"]["filter"]["query"]
