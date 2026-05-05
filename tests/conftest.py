import os

# Set env vars before any module imports
os.environ.setdefault("ANTHROPIC_API_KEY", "test-key")
os.environ.setdefault("DATADOG_API_KEY", "dd-key")
os.environ.setdefault("DATADOG_APP_KEY", "dd-app-key")
os.environ.setdefault("KIBANA_URL", "https://kibana.test")
os.environ.setdefault("KIBANA_API_KEY", "kb-key")

import pytest
from orion_incident_agent.context import RequestContext, make_demo_context

@pytest.fixture
def demo_context():
    return make_demo_context("werner")
