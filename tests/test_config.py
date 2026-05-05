import os
from unittest.mock import patch

def test_settings_load_from_env():
    env = {
        "ANTHROPIC_API_KEY": "test-key",
        "DATADOG_API_KEY": "dd-key",
        "DATADOG_APP_KEY": "dd-app-key",
        "KIBANA_URL": "https://kibana.test",
        "KIBANA_API_KEY": "kb-key",
        "CODEBASE_ROOT": "/tmp/pltsci-orion",
        "CLAUDE_MODEL": "claude-opus-4-7",
        "USE_BEDROCK": "false",
    }
    with patch.dict(os.environ, env):
        from importlib import reload
        import orion_incident_agent.config as cfg
        reload(cfg)
        assert cfg.settings.anthropic_api_key == "test-key"
        assert cfg.settings.claude_model == "claude-opus-4-7"
        assert cfg.settings.max_tool_turns == 10
