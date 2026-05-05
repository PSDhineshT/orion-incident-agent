from orion_incident_agent.context import RequestContext, make_demo_context

def test_make_demo_context_sets_deployment():
    ctx = make_demo_context("werner")
    assert ctx.deployment_code == "werner"

def test_make_demo_context_grants_all_sources():
    ctx = make_demo_context("werner")
    assert "datadog" in ctx.allowed_sources
    assert "cloudwatch" in ctx.allowed_sources
    assert "kibana" in ctx.allowed_sources

def test_make_demo_context_different_deployments():
    ctx_a = make_demo_context("werner")
    ctx_b = make_demo_context("maverick")
    assert ctx_a.deployment_code == "werner"
    assert ctx_b.deployment_code == "maverick"
