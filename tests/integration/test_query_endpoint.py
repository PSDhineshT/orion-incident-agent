import os
import pytest
from unittest.mock import patch
from fastapi.testclient import TestClient

@pytest.fixture(autouse=True)
def patch_settings():
    with patch.dict(os.environ, {
        "ANTHROPIC_API_KEY": "test-key",
        "DATADOG_API_KEY": "dd",
        "DATADOG_APP_KEY": "dd-app",
        "KIBANA_URL": "https://kibana.test",
        "KIBANA_API_KEY": "kb",
        "CODEBASE_ROOT": "/tmp",
    }):
        yield

@pytest.fixture
def client():
    from orion_incident_agent.main import app
    return TestClient(app)

def _mock_agent_result():
    return {
        "answer": "Job JOB-8821 is stalled due to geocoder timeout.",
        "root_cause": "GeocoderTimeoutException",
        "evidence": [
            {
                "timestamp": "2026-05-05T13:24:00Z",
                "level": "error",
                "message": "GeocoderTimeoutException",
                "context": {"job_id": "JOB-8821"},
                "source": "datadog",
            }
        ],
        "code_context": None,
        "suggested_actions": ["Check geocoder health"],
        "unavailable_sources": [],
    }

def test_query_returns_200_for_valid_request(client):
    with patch("orion_incident_agent.main.run_agent", return_value=_mock_agent_result()):
        response = client.post(
            "/query",
            json={"question": "Why is JOB-8821 stuck?", "deployment_code": "werner"},
        )
    assert response.status_code == 200
    data = response.json()
    assert data["answer"] == "Job JOB-8821 is stalled due to geocoder timeout."
    assert len(data["evidence"]) == 1

def test_query_passes_deployment_to_agent(client):
    captured = {}

    def capture(question, context, summary_mode=False):
        captured["deployment"] = context.deployment_code
        return _mock_agent_result()

    with patch("orion_incident_agent.main.run_agent", side_effect=capture):
        client.post(
            "/query",
            json={"question": "Why is JOB-8821 stuck?", "deployment_code": "werner"},
        )

    assert captured["deployment"] == "werner"

def test_query_returns_422_for_missing_question(client):
    response = client.post("/query", json={"deployment_code": "werner"})
    assert response.status_code == 422

def test_query_returns_422_for_missing_deployment(client):
    response = client.post("/query", json={"question": "Why is job stuck?"})
    assert response.status_code == 422
