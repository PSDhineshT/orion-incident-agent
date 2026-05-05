import json
from datetime import datetime, timezone
import anthropic
from ..config import settings
from ..context import RequestContext
from ..tools.datadog import query_datadog
from ..tools.cloudwatch import list_cloudwatch_log_groups, query_cloudwatch, query_cloudwatch_insights
from ..tools.kibana import query_kibana
from ..tools.codebase import search_codebase, read_codebase_file
from .tool_registry import TOOLS
from .system_prompt import QUERY_SYSTEM_PROMPT, SUMMARY_SYSTEM_PROMPT

if settings.use_bedrock:
    client = anthropic.AnthropicBedrock(aws_region=settings.aws_bedrock_region)
else:
    client = anthropic.Anthropic(api_key=settings.anthropic_api_key)

_LOG_SOURCE_TOOLS = {"query_datadog", "query_cloudwatch", "query_cloudwatch_insights", "query_kibana"}

# Maps each log-source tool name to its feature flag.
_SOURCE_FLAGS: dict[str, bool] = {
    "query_datadog": settings.enable_datadog,
    "list_cloudwatch_log_groups": settings.enable_cloudwatch,
    "query_cloudwatch": settings.enable_cloudwatch,
    "query_cloudwatch_insights": settings.enable_cloudwatch,
    "query_kibana": settings.enable_kibana,
}

# Tools available this run (disabled sources removed so Claude never attempts them).
_ACTIVE_TOOLS = [t for t in TOOLS if _SOURCE_FLAGS.get(t["name"], True)]

# Sources that are disabled — reported as unavailable in every response.
_DISABLED_SOURCES = [
    name.replace("query_", "")
    for name, enabled in _SOURCE_FLAGS.items()
    if not enabled
]

def _extract_json(text: str) -> str:
    """Extract the first complete JSON object from Claude's response, ignoring surrounding prose or code fences."""
    text = text.strip()
    # Find the first { and last } to extract the JSON object
    start = text.find("{")
    end = text.rfind("}")
    if start != -1 and end != -1 and end > start:
        return text[start:end + 1]
    return text


def _execute_tool(name: str, inputs: dict, context: RequestContext) -> str:
    deployment = context.deployment_code
    try:
        if name == "list_cloudwatch_log_groups":
            result = list_cloudwatch_log_groups(prefix=inputs.get("prefix", ""))
        elif name == "query_datadog":
            result = query_datadog(
                query=inputs["query"],
                time_range=inputs["time_range"],
                deployment=deployment,
                level=inputs.get("level", "error"),
            )
        elif name == "query_cloudwatch_insights":
            result = query_cloudwatch_insights(
                log_group=inputs["log_group"],
                query_string=inputs["query_string"],
                deployment=deployment,
                time_range=inputs.get("time_range", "last_2_hours"),
                start_time=inputs.get("start_time"),
                end_time=inputs.get("end_time"),
            )
        elif name == "query_cloudwatch":
            result = query_cloudwatch(
                log_group=inputs["log_group"],
                filter_pattern=inputs["filter_pattern"],
                deployment=deployment,
                time_range=inputs.get("time_range", "last_2_hours"),
                start_time=inputs.get("start_time"),
                end_time=inputs.get("end_time"),
            )
        elif name == "query_kibana":
            result = query_kibana(
                query=inputs["query"],
                time_range=inputs["time_range"],
                deployment=deployment,
            )
        elif name == "search_codebase":
            result = search_codebase(keyword=inputs["keyword"])
        elif name == "read_codebase_file":
            result = read_codebase_file(
                path=inputs["path"],
                line_hint=inputs.get("line_hint"),
            )
        else:
            result = {"error": f"Unknown tool: {name}"}
    except RuntimeError as e:
        result = {"error": str(e)}
    return json.dumps(result)


def run_agent(question: str, context: RequestContext, summary_mode: bool = False) -> dict:
    system = SUMMARY_SYSTEM_PROMPT if summary_mode else QUERY_SYSTEM_PROMPT
    messages: list[dict] = [{"role": "user", "content": question}]
    unavailable_sources: list[str] = list(_DISABLED_SOURCES)
    turns = 0

    while turns < settings.max_tool_turns:
        response = client.messages.create(
            model=settings.claude_model,
            max_tokens=4096,
            system=system,
            tools=_ACTIVE_TOOLS,
            messages=messages,
        )
        messages.append({"role": "assistant", "content": response.content})

        if response.stop_reason == "end_turn":
            break

        if response.stop_reason == "tool_use":
            tool_results = []
            for block in response.content:
                if block.type == "tool_use":
                    raw_output = _execute_tool(block.name, block.input, context)
                    parsed_output = json.loads(raw_output)
                    if isinstance(parsed_output, dict) and "error" in parsed_output:
                        error_val = parsed_output["error"]
                        if error_val.endswith("_unavailable") and block.name in _LOG_SOURCE_TOOLS:
                            unavailable_sources.append(error_val.replace("_unavailable", ""))
                    tool_results.append({
                        "type": "tool_result",
                        "tool_use_id": block.id,
                        "content": raw_output,
                    })
            messages.append({"role": "user", "content": tool_results})
            turns += 1
        else:
            break

    if response.stop_reason == "tool_use":
        response = client.messages.create(
            model=settings.claude_model,
            max_tokens=4096,
            system=system,
            messages=messages,
        )

    final_text = ""
    for block in response.content:
        if block.type == "text":
            final_text = block.text
            break

    try:
        result = json.loads(_extract_json(final_text))
    except (json.JSONDecodeError, TypeError):
        result = {
            "answer": final_text or "Unable to generate answer.",
            "suggested_actions": [],
            "evidence": [],
        }

    result["unavailable_sources"] = list(
        dict.fromkeys(unavailable_sources + result.get("unavailable_sources", []))
    )
    if summary_mode:
        result.setdefault("generated_at", datetime.now(timezone.utc).isoformat())
    return result
