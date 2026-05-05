import os
import json
import pytest
import boto3
from moto import mock_aws
from unittest.mock import patch

_BASE_ENV = {
    "ANTHROPIC_API_KEY": "test-key",
    "DATADOG_API_KEY": "dd-key",
    "DATADOG_APP_KEY": "dd-app-key",
    "KIBANA_URL": "https://kibana.test",
    "KIBANA_API_KEY": "kb-key",
    "AWS_REGION": "us-east-1",
    "CLOUDWATCH_AWS_PROFILE": "",  # no real profile in tests — moto handles auth
    "USE_BEDROCK": "false",
    "CLAUDE_MODEL": "claude-opus-4-7",
}

LOG_GROUP = "/orion/worker-queues"
LOG_STREAM = "orion-worker-1"

@mock_aws
def test_query_cloudwatch_returns_normalised_entries():
    with patch.dict(os.environ, _BASE_ENV):
        from importlib import reload
        import orion_incident_agent.config as cfg
        reload(cfg)
        from orion_incident_agent.tools import cloudwatch
        reload(cloudwatch)

        client = boto3.client("logs", region_name="us-east-1")
        client.create_log_group(logGroupName=LOG_GROUP)
        client.create_log_stream(logGroupName=LOG_GROUP, logStreamName=LOG_STREAM)
        import time
        client.put_log_events(
            logGroupName=LOG_GROUP,
            logStreamName=LOG_STREAM,
            logEvents=[
                {
                    "timestamp": int(time.time() * 1000),
                    "message": json.dumps({
                        "level": "error",
                        "message": "GeocoderTimeoutException for JOB-8821",
                        "job_id": "JOB-8821",
                    }),
                }
            ],
        )
        results = cloudwatch.query_cloudwatch(LOG_GROUP, "GeocoderTimeout", deployment="werner", time_range="last_1_hour")
        assert isinstance(results, list)
        assert len(results) >= 1
        for r in results:
            assert r["source"] == "cloudwatch"
            assert r["context"]["deployment_code"] == "werner"

@mock_aws
def test_query_cloudwatch_raises_on_missing_log_group():
    with patch.dict(os.environ, _BASE_ENV):
        from importlib import reload
        import orion_incident_agent.config as cfg
        reload(cfg)
        from orion_incident_agent.tools import cloudwatch
        reload(cloudwatch)

        with pytest.raises(RuntimeError, match="cloudwatch_unavailable"):
            cloudwatch.query_cloudwatch("/orion/does-not-exist", "pattern", deployment="werner", time_range="last_1_hour")
