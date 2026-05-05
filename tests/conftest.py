import pytest
from orion_incident_agent.context import RequestContext, make_demo_context

@pytest.fixture
def demo_context():
    return make_demo_context("werner")
