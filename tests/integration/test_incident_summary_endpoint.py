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

def _mock_summary_result():
    return {
        "summary": {
            "title": "Job JOB-8821 stalled at geofence — geocoder degraded",
            "severity": "high",
            "status": "ongoing",
            "affected": {
                "job_id": "JOB-8821",
                "driver": "John Smith",
                "deployment": "werner",
                "entities": ["STEP-44"],
            },
        },
        "timeline": [
            {"time": "2026-05-05T13:12:00Z", "event": "Step 2 geofence check started", "source": "cloudwatch"},
            {"time": "2026-05-05T13:24:00Z", "event": "GeocoderTimeoutException — retries exhausted", "source": "cloudwatch"},
        ],
        "root_cause": {
            "hypothesis": "Geocoder service degraded for werner.",
            "confidence": "high",
            "code_reference": {
                "file": "packages/orion-workflow/src/app/Services/StepService.php",
                "finding": "After 3 retries, step stays active with no further action",
            },
        },
        "suggested_actions": ["Check geocoder health in Grafana"],
        "evidence_sources": ["datadog", "cloudwatch"],
        "generated_at": "2026-05-05T15:00:00Z",
        "unavailable_sources": [],
    }

def test_incident_summary_returns_200_with_job_id(client):
    with patch("orion_incident_agent.main.run_agent", return_value=_mock_summary_result()):
        response = client.post(
            "/incident-summary",
            json={"deployment_code": "werner", "job_id": "JOB-8821", "time_range": "last_2_hours"},
        )
    assert response.status_code == 200
    data = response.json()
    assert data["summary"]["severity"] == "high"
    assert len(data["timeline"]) == 2
    assert data["root_cause"]["confidence"] == "high"

def test_incident_summary_returns_200_without_job_id(client):
    with patch("orion_incident_agent.main.run_agent", return_value=_mock_summary_result()):
        response = client.post(
            "/incident-summary",
            json={"deployment_code": "werner", "time_range": "last_1_hour"},
        )
    assert response.status_code == 200

def test_incident_summary_passes_summary_mode_true(client):
    captured = {}

    def capture(question, context, summary_mode=False):
        captured["summary_mode"] = summary_mode
        return _mock_summary_result()

    with patch("orion_incident_agent.main.run_agent", side_effect=capture):
        client.post(
            "/incident-summary",
            json={"deployment_code": "werner", "job_id": "JOB-8821"},
        )

    assert captured["summary_mode"] is True

def test_incident_summary_returns_422_for_missing_deployment(client):
    response = client.post("/incident-summary", json={"job_id": "JOB-8821"})
    assert response.status_code == 422
