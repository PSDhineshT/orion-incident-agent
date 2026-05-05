from pydantic import model_validator
from pydantic_settings import BaseSettings

class Settings(BaseSettings):
    # Set USE_BEDROCK=true to use AWS Bedrock via boto3 SSO credentials instead of a direct API key.
    use_bedrock: bool = False
    anthropic_api_key: str = ""  # required when use_bedrock=False
    aws_bedrock_region: str = "us-west-2"

    # Log source feature flags — set to false to skip that tool entirely.
    enable_datadog: bool = True
    enable_cloudwatch: bool = True
    enable_kibana: bool = True

    datadog_api_key: str = ""
    datadog_app_key: str = ""
    datadog_site: str = "datadoghq.com"
    kibana_url: str = ""
    kibana_api_key: str = ""
    aws_region: str = "us-east-1"
    # AWS profile for CloudWatch — may differ from the Bedrock profile.
    # Leave empty to use the default credential chain (e.g. same profile as shell).
    cloudwatch_aws_profile: str = ""
    codebase_root: str = "/srv/pltsci/pltsci-orion"
    claude_model: str = "claude-opus-4-7"
    max_tool_turns: int = 10

    model_config = {"env_file": ".env", "env_file_encoding": "utf-8"}

    @model_validator(mode="after")
    def require_api_key_when_not_bedrock(self) -> "Settings":
        if not self.use_bedrock and not self.anthropic_api_key:
            raise ValueError("ANTHROPIC_API_KEY is required when USE_BEDROCK is not set")
        return self

settings = Settings()
