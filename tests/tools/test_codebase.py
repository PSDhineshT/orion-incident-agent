import os
import pytest
from pathlib import Path
from unittest.mock import patch

_BASE_ENV = {
    "ANTHROPIC_API_KEY": "test-key",
    "DATADOG_API_KEY": "dd-key",
    "DATADOG_APP_KEY": "dd-app-key",
    "KIBANA_URL": "https://kibana.test",
    "KIBANA_API_KEY": "kb-key",
}

@pytest.fixture
def fake_codebase(tmp_path):
    php_dir = tmp_path / "packages" / "orion-workflow" / "src" / "app" / "Services"
    php_dir.mkdir(parents=True)
    php_file = php_dir / "StepService.php"
    php_file.write_text(
        "<?php\n// line 1\nclass StepService {\n    // GeocoderTimeoutException thrown here\n    public function check() {}\n}\n"
    )
    return tmp_path

def test_search_codebase_finds_keyword(fake_codebase):
    with patch.dict(os.environ, {**_BASE_ENV, "CODEBASE_ROOT": str(fake_codebase)}):
        from importlib import reload
        import orion_incident_agent.config as cfg
        reload(cfg)
        from orion_incident_agent.tools import codebase
        reload(codebase)
        results = codebase.search_codebase("GeocoderTimeoutException")
        assert len(results) >= 1
        assert "StepService.php" in results[0]["file"]
        assert results[0]["line"] > 0

def test_search_codebase_returns_empty_for_missing_keyword(fake_codebase):
    with patch.dict(os.environ, {**_BASE_ENV, "CODEBASE_ROOT": str(fake_codebase)}):
        from importlib import reload
        import orion_incident_agent.config as cfg
        reload(cfg)
        from orion_incident_agent.tools import codebase
        reload(codebase)
        results = codebase.search_codebase("ThisClassDoesNotExistAnywhere")
        assert results == []

def test_read_codebase_file_returns_content(fake_codebase):
    with patch.dict(os.environ, {**_BASE_ENV, "CODEBASE_ROOT": str(fake_codebase)}):
        from importlib import reload
        import orion_incident_agent.config as cfg
        reload(cfg)
        from orion_incident_agent.tools import codebase
        reload(codebase)
        result = codebase.read_codebase_file(
            "packages/orion-workflow/src/app/Services/StepService.php"
        )
        assert "content" in result
        assert "StepService" in result["content"]

def test_read_codebase_file_returns_error_for_missing_file(fake_codebase):
    with patch.dict(os.environ, {**_BASE_ENV, "CODEBASE_ROOT": str(fake_codebase)}):
        from importlib import reload
        import orion_incident_agent.config as cfg
        reload(cfg)
        from orion_incident_agent.tools import codebase
        reload(codebase)
        result = codebase.read_codebase_file("packages/does/not/exist.php")
        assert "error" in result
