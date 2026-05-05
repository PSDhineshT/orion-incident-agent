from dataclasses import dataclass, field

@dataclass
class RequestContext:
    deployment_code: str
    allowed_sources: set[str] = field(default_factory=set)

def make_demo_context(deployment_code: str) -> RequestContext:
    return RequestContext(
        deployment_code=deployment_code,
        allowed_sources={"datadog", "cloudwatch", "kibana"},
    )
