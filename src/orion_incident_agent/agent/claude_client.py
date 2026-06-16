import json
from datetime import datetime, timezone
import anthropic
from ..config import settings
from ..context import RequestContext
from ..tools.datadog import query_datadog
from ..tools.cloudwatch import list_cloudwatch_log_groups, query_cloudwatch, query_cloudwatch_insights, query_incident_history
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

# The query tools that represent each log source (one per source).
_SOURCE_QUERY_TOOLS = {"query_datadog", "query_cloudwatch", "query_cloudwatch_insights", "query_kibana"}

# Which sources are enabled and must be queried.
_REQUIRED_SOURCES: dict[str, str] = {}
if settings.enable_datadog:
    _REQUIRED_SOURCES["datadog"] = "query_datadog"
if settings.enable_cloudwatch:
    _REQUIRED_SOURCES["cloudwatch"] = "query_cloudwatch or query_cloudwatch_insights"
if settings.enable_kibana:
    _REQUIRED_SOURCES["kibana"] = "query_kibana"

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
        elif name == "query_incident_history":
            result = query_incident_history(
                exception_pattern=inputs["exception_pattern"],
                deployment=deployment,
                log_group=inputs["log_group"],
                lookback_days=inputs.get("lookback_days", 30),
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
    # Truncate large list results to avoid blowing the context window.
    if isinstance(result, list) and len(result) > 20:
        result = result[:20]
    serialized = json.dumps(result)
    # Hard cap: if a single tool result is still very large, drop entries until it fits.
    if isinstance(result, list) and len(serialized) > 12000:
        while len(serialized) > 12000 and result:
            result = result[:-1]
        serialized = json.dumps(result)
    return serialized


def _sources_queried(messages: list[dict]) -> set[str]:
    """Return the set of log source names that have been queried so far."""
    queried = set()
    for msg in messages:
        if msg["role"] != "assistant":
            continue
        for block in msg.get("content", []):
            if not hasattr(block, "type") or block.type != "tool_use":
                continue
            if block.name == "query_datadog":
                queried.add("datadog")
            elif block.name in ("query_cloudwatch", "query_cloudwatch_insights"):
                queried.add("cloudwatch")
            elif block.name == "query_kibana":
                queried.add("kibana")
    return queried


def run_agent(question: str, context: RequestContext, summary_mode: bool = False) -> dict:
    system = SUMMARY_SYSTEM_PROMPT if summary_mode else QUERY_SYSTEM_PROMPT
    messages: list[dict] = [{"role": "user", "content": question}]
    unavailable_sources: list[str] = list(_DISABLED_SOURCES)
    # Collect raw log entries per source so we can backfill evidence if Claude omits them.
    source_evidence: dict[str, list[dict]] = {}
    turns = 0

    while turns < settings.max_tool_turns:
        try:
            response = client.messages.create(
                model=settings.claude_model,
                max_tokens=4096,
                system=system,
                tools=_ACTIVE_TOOLS,
                messages=messages,
                temperature=0,
            )
        except anthropic.BadRequestError as e:
            if "prompt is too long" in str(e):
                break
            raise
        messages.append({"role": "assistant", "content": response.content})

        if response.stop_reason == "end_turn":
            skipped = set(_REQUIRED_SOURCES) - _sources_queried(messages) - set(unavailable_sources)
            if skipped and turns < settings.max_tool_turns - 1:
                nudge = (
                    f"You have not queried the following enabled log sources yet: {', '.join(sorted(skipped))}. "
                    f"You MUST query them before giving your final answer. "
                    f"Call the appropriate tools now."
                )
                messages.append({"role": "user", "content": nudge})
                turns += 1
                continue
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
                    elif isinstance(parsed_output, list) and block.name in _LOG_SOURCE_TOOLS:
                        # Track raw results so we can backfill evidence later.
                        source_name = (
                            "cloudwatch" if block.name in ("query_cloudwatch", "query_cloudwatch_insights")
                            else block.name.replace("query_", "")
                        )
                        source_evidence.setdefault(source_name, []).extend(parsed_output)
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
        try:
            response = client.messages.create(
                model=settings.claude_model,
                max_tokens=4096,
                system=system,
                messages=messages,
                temperature=0,
            )
        except anthropic.BadRequestError as e:
            if "prompt is too long" not in str(e):
                raise
            # Context too large — keep only the original question and ask for a final answer.
            trimmed = [messages[0], {"role": "user", "content": "Context window limit reached. Based on all evidence gathered, reply with the required JSON only."}]
            response = client.messages.create(
                model=settings.claude_model,
                max_tokens=4096,
                system=system,
                messages=trimmed,
                temperature=0,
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

    # Backfill evidence for any source Claude queried but didn't include in its JSON.
    existing_sources = {e.get("source", "").split("_")[0] for e in result.get("evidence", [])}
    for source_name, entries in source_evidence.items():
        if source_name not in existing_sources and entries:
            result.setdefault("evidence", []).extend(entries[:5])
    if summary_mode:
        result.setdefault("generated_at", datetime.now(timezone.utc).isoformat())
    return result
