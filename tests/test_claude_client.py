import json
import os
import pytest
from unittest.mock import patch, MagicMock
from orion_incident_agent.context import make_demo_context

@pytest.fixture(autouse=True)
def patch_settings(tmp_path):
    with patch.dict(os.environ, {
        "ANTHROPIC_API_KEY": "test-anthropic-key",
        "DATADOG_API_KEY": "dd-key",
        "DATADOG_APP_KEY": "dd-app-key",
        "KIBANA_URL": "https://kibana.test",
        "KIBANA_API_KEY": "kb-key",
        "CODEBASE_ROOT": str(tmp_path),
    }):
        yield

def _make_mock_response(stop_reason: str, content: list):
    mock_response = MagicMock()
    mock_response.stop_reason = stop_reason
    blocks = []
    for item in content:
        block = MagicMock()
        block.type = item["type"]
        if item["type"] == "text":
            block.text = item["text"]
        elif item["type"] == "tool_use":
            block.id = item["id"]
            block.name = item["name"]
            block.input = item["input"]
        blocks.append(block)
    mock_response.content = blocks
    return mock_response

def test_run_agent_returns_parsed_answer():
    context = make_demo_context("werner")
    answer_json = json.dumps({
        "answer": "Job is stalled due to geocoder timeout.",
        "root_cause": "GeocoderTimeoutException",
        "evidence": [],
        "code_context": None,
        "suggested_actions": ["Check geocoder health"],
        "unavailable_sources": [],
    })
    mock_response = _make_mock_response("end_turn", [{"type": "text", "text": answer_json}])

    with patch("orion_incident_agent.agent.claude_client.client") as mock_client:
        mock_client.messages.create.return_value = mock_response
        from orion_incident_agent.agent.claude_client import run_agent
        result = run_agent("Why is JOB-8821 stuck?", context)

    assert result["answer"] == "Job is stalled due to geocoder timeout."
    assert result["root_cause"] == "GeocoderTimeoutException"

def test_run_agent_calls_tool_and_loops():
    context = make_demo_context("werner")
    tool_response = _make_mock_response("tool_use", [
        {
            "type": "tool_use",
            "id": "toolu_001",
            "name": "query_datadog",
            "input": {"query": "job_id:JOB-8821", "time_range": "last_2_hours"},
        }
    ])
    answer_json = json.dumps({
        "answer": "Stalled due to geocoder.",
        "root_cause": None,
        "evidence": [],
        "code_context": None,
        "suggested_actions": [],
        "unavailable_sources": [],
    })
    final_response = _make_mock_response("end_turn", [{"type": "text", "text": answer_json}])

    with patch("orion_incident_agent.agent.claude_client.client") as mock_client, \
         patch("orion_incident_agent.agent.claude_client.query_datadog", return_value=[]) as mock_dd:
        mock_client.messages.create.side_effect = [tool_response, final_response]
        from orion_incident_agent.agent.claude_client import run_agent
        result = run_agent("Why is JOB-8821 stuck?", context)

    mock_dd.assert_called_once()
    assert "answer" in result

def test_run_agent_marks_unavailable_source_on_tool_error():
    context = make_demo_context("werner")
    tool_response = _make_mock_response("tool_use", [
        {
            "type": "tool_use",
            "id": "toolu_002",
            "name": "query_datadog",
            "input": {"query": "job_id:JOB-1", "time_range": "last_1_hour"},
        }
    ])
    answer_json = json.dumps({
        "answer": "Could not fully investigate.",
        "root_cause": None,
        "evidence": [],
        "code_context": None,
        "suggested_actions": [],
        "unavailable_sources": [],
    })
    final_response = _make_mock_response("end_turn", [{"type": "text", "text": answer_json}])

    with patch("orion_incident_agent.agent.claude_client.client") as mock_client, \
         patch("orion_incident_agent.agent.claude_client.query_datadog", side_effect=RuntimeError("datadog_unavailable")):
        mock_client.messages.create.side_effect = [tool_response, final_response]
        from orion_incident_agent.agent.claude_client import run_agent
        result = run_agent("Why is JOB-1 stuck?", context)

    assert "datadog" in result["unavailable_sources"]

def test_run_agent_makes_final_call_on_budget_exhaustion(monkeypatch):
    context = make_demo_context("werner")
    tool_response = _make_mock_response("tool_use", [
        {
            "type": "tool_use",
            "id": "toolu_003",
            "name": "query_datadog",
            "input": {"query": "job_id:JOB-1", "time_range": "last_1_hour"},
        }
    ])
    answer_json = json.dumps({
        "answer": "Best guess with limited data.",
        "root_cause": None,
        "evidence": [],
        "code_context": None,
        "suggested_actions": [],
        "unavailable_sources": [],
    })
    final_response = _make_mock_response("end_turn", [{"type": "text", "text": answer_json}])

    with patch("orion_incident_agent.agent.claude_client.client") as mock_client, \
         patch("orion_incident_agent.agent.claude_client.query_datadog", return_value=[]), \
         patch("orion_incident_agent.agent.claude_client.settings") as mock_settings:
        mock_settings.max_tool_turns = 1
        mock_settings.claude_model = "claude-test"
        mock_client.messages.create.side_effect = [tool_response, final_response]
        from orion_incident_agent.agent.claude_client import run_agent
        result = run_agent("Why is JOB-1 stuck?", context)

    assert result["answer"] == "Best guess with limited data."
    assert mock_client.messages.create.call_count == 2
