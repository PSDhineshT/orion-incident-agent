from pydantic_settings import BaseSettings

class Settings(BaseSettings):
    anthropic_api_key: str
    datadog_api_key: str
    datadog_app_key: str
    datadog_site: str = "datadoghq.com"
    kibana_url: str
    kibana_api_key: str
    aws_region: str = "us-east-1"
    codebase_root: str = "/srv/pltsci/pltsci-orion"
    claude_model: str = "claude-opus-4-7"
    max_tool_turns: int = 10

    model_config = {"env_file": ".env", "env_file_encoding": "utf-8"}

settings = Settings()
