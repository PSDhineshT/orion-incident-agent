from orion_incident_agent.agent.tool_registry import TOOLS


def test_all_tools_defined():
    names = {t["name"] for t in TOOLS}
    assert names == {
        "query_datadog",
        "list_cloudwatch_log_groups",
        "query_cloudwatch",
        "query_cloudwatch_insights",
        "query_kibana",
        "search_codebase",
        "read_codebase_file",
    }


def test_each_tool_has_required_claude_fields():
    for tool in TOOLS:
        assert "name" in tool
        assert "description" in tool
        assert "input_schema" in tool
        schema = tool["input_schema"]
        assert schema["type"] == "object"
        assert "properties" in schema
        assert "required" in schema
