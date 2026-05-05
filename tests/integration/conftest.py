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
